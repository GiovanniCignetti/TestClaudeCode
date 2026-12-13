"""Site self-service : inscription, essai gratuit, paiement Stripe, désinscription.

Aucune interaction humaine : le client décrit son activité, l'agent d'onboarding
crée son profil, il confirme son email (double opt-in), reçoit 14 jours de
digests gratuits, puis paie via un lien de paiement Stripe.

  uvicorn veille_ao.web:app --port 8000

Variables : PUBLIC_URL, STRIPE_PAYMENT_LINK, STRIPE_WEBHOOK_SECRET, PRIX_MENSUEL,
SMTP_* (emails de confirmation), DB_PATH.
"""

from __future__ import annotations

import html
import os
import time
import urllib.parse
from collections import defaultdict, deque

from fastapi import FastAPI, Form, HTTPException, Request
from fastapi.responses import HTMLResponse, RedirectResponse

from . import mailer
from .onboarding import ProfileBuilderAgent, parse_departements
from .subscribers import TRIAL_DAYS, SubscriberStore

try:
    from dotenv import load_dotenv

    load_dotenv()
except ImportError:
    pass

app = FastAPI(title="Veille appels d'offres", docs_url=None, redoc_url=None)
_state: dict = {}


def store() -> SubscriberStore:
    if "store" not in _state:
        _state["store"] = SubscriberStore(os.environ.get("DB_PATH", "data/veille.sqlite3"))
    return _state["store"]


def builder() -> ProfileBuilderAgent:
    if "builder" not in _state:
        _state["builder"] = ProfileBuilderAgent()
    return _state["builder"]


def public_url() -> str:
    return os.environ.get("PUBLIC_URL", "http://localhost:8000").rstrip("/")


PRIX = lambda: os.environ.get("PRIX_MENSUEL", "29 € HT / mois")  # noqa: E731
_hits: dict[str, deque] = defaultdict(deque)


def rate_limited(ip: str, limit: int = 5, window: float = 3600) -> bool:
    q, now = _hits[ip], time.time()
    while q and now - q[0] > window:
        q.popleft()
    if len(q) >= limit:
        return True
    q.append(now)
    return False


CSS = """
*{box-sizing:border-box}body{margin:0;font-family:system-ui,-apple-system,sans-serif;color:#14213d;background:#f7f8fb;line-height:1.55}
.wrap{max-width:760px;margin:auto;padding:32px 20px}
.hero h1{font-size:38px;line-height:1.15;margin:24px 0 12px}.hero p{font-size:19px;color:#3d4a66}
.card{background:#fff;border:1px solid #e3e7ef;border-radius:14px;padding:24px;margin:24px 0}
.steps{display:grid;grid-template-columns:repeat(3,1fr);gap:14px}.steps div{background:#fff;border:1px solid #e3e7ef;border-radius:12px;padding:16px;font-size:15px}
.steps b{display:block;font-size:22px;color:#2a6df4}
label{display:block;font-weight:600;margin:14px 0 6px}input,textarea{width:100%;padding:12px;border:1px solid #c9d1e0;border-radius:10px;font:inherit}
textarea{min-height:110px}button{margin-top:18px;background:#2a6df4;color:#fff;border:0;border-radius:10px;padding:14px 22px;font-size:17px;font-weight:600;cursor:pointer}
.small{font-size:13px;color:#66718a}.tag{display:inline-block;background:#eef3ff;color:#2a6df4;border-radius:20px;padding:3px 10px;margin:3px;font-size:14px}
.hp{position:absolute;left:-5000px}@media(max-width:640px){.steps{grid-template-columns:1fr}.hero h1{font-size:30px}}
"""


def page(title: str, body: str) -> HTMLResponse:
    return HTMLResponse(
        f'<!DOCTYPE html><html lang="fr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
        f"<title>{html.escape(title)}</title><style>{CSS}</style></head><body><div class=wrap>{body}"
        '<p class=small style="margin-top:40px">Données : BOAMP, DILA (Licence Ouverte). '
        '<a href="/cgv">CGV</a> · <a href="/confidentialite">Confidentialité</a> · <a href="/mentions-legales">Mentions légales</a></p>'
        "</div></body></html>"
    )


@app.get("/", response_class=HTMLResponse)
def landing() -> HTMLResponse:
    return page("Les appels d'offres publics faits pour vous, chaque matin", f"""
<div class=hero><h1>Les appels d'offres publics qui comptent pour <em>votre</em> métier, chaque matin.</h1>
<p>Plus de 1 000 avis de marché paraissent chaque semaine au BOAMP. Une IA les lit tous, écarte le hors-sujet
et vous envoie seulement ceux qui vous concernent, notés et expliqués en une phrase.</p></div>
<div class=steps><div><b>1</b>Décrivez votre activité en deux phrases.</div>
<div><b>2</b>Notre IA configure votre veille : mots-clés, exclusions, zone.</div>
<div><b>3</b>Chaque matin, un email court : les avis pertinents, triés de 0 à 100.</div></div>
<div class=card><h2 style="margin-top:0">Essai gratuit {TRIAL_DAYS} jours, sans carte bancaire</h2>
<form method=post action=/inscription>
<label for=activite>Votre activité</label>
<textarea id=activite name=activite required maxlength=2000 placeholder="Ex. : bureau d'études de 5 personnes spécialisé en photovoltaïque et bornes de recharge, études et maîtrise d'œuvre, pas de pose."></textarea>
<label for=departements>Départements où vous intervenez <span class=small>(vide = toute la France)</span></label>
<input id=departements name=departements placeholder="31, 34, 81">
<label for=email>Email professionnel</label><input id=email name=email type=email required>
<input class=hp name=site tabindex=-1 autocomplete=off>
<label class=small style="font-weight:400"><input type=checkbox name=accord required style="width:auto"> J'accepte les <a href="/cgv">CGV</a>
et de recevoir le digest quotidien (désinscription en un clic).</label>
<button>Démarrer mon essai gratuit</button></form>
<p class=small>Ensuite {html.escape(PRIX())}, sans engagement. Les scores sont produits par une IA à partir du résumé de l'avis :
vérifiez toujours le dossier de consultation.</p></div>""")


@app.post("/inscription", response_class=HTMLResponse)
def inscription(request: Request, activite: str = Form(...), email: str = Form(...),
                departements: str = Form(""), accord: str = Form(""), site: str = Form("")) -> HTMLResponse:
    if site:  # pot de miel anti-robots
        return page("Merci", "<h1>Merci !</h1>")
    if not accord or "@" not in email or len(activite.strip()) < 20:
        raise HTTPException(400, "Formulaire incomplet : décrivez votre activité (20 caractères minimum).")
    if rate_limited(request.client.host if request.client else "?"):
        raise HTTPException(429, "Trop d'inscriptions depuis cette adresse, réessayez plus tard.")
    try:
        profile = builder().build(activite.strip(), email.strip().lower(), parse_departements(departements))
    except ValueError as exc:
        raise HTTPException(400, str(exc))
    sub = store().create(profile)
    confirm = f"{public_url()}/confirmer?t={sub.token}"
    tags = "".join(f"<span class=tag>{html.escape(k)}</span>" for k in profile.mots_cles)
    if mailer.smtp_configured():
        mailer.send(sub.email, "Confirmez votre veille appels d'offres",
                    f"Bonjour,\n\nConfirmez votre adresse pour démarrer votre essai gratuit :\n{confirm}\n\n"
                    "Si vous n'êtes pas à l'origine de cette demande, ignorez cet email.",
                    f'<p>Bonjour,</p><p><a href="{html.escape(confirm)}">Confirmez votre adresse</a> pour démarrer '
                    "votre essai gratuit.</p><p>Si vous n'êtes pas à l'origine de cette demande, ignorez cet email.</p>")
        next_step = f"<p>Un email de confirmation vient d'être envoyé à <b>{html.escape(sub.email)}</b>.</p>"
    else:
        next_step = f'<p class=small>(Mode développement, SMTP non configuré) <a href="{html.escape(confirm)}">Confirmer</a></p>'
    return page("Votre veille est prête", f"""<h1>Votre veille est prête</h1>
<div class=card><h3 style="margin-top:0">{html.escape(profile.nom)}</h3><p>{html.escape(profile.metier)}</p>
<p><b>Mots-clés surveillés :</b><br>{tags}</p>
<p><b>Zone :</b> {html.escape(', '.join(profile.departements) or 'France entière')}</p></div>{next_step}""")


@app.get("/confirmer", response_class=HTMLResponse)
def confirmer(t: str) -> HTMLResponse:
    sub = store().confirm(t)
    if not sub:
        raise HTTPException(404, "Lien invalide.")
    return page("C'est parti", f"<h1>C'est parti !</h1><p>Votre premier digest arrive demain matin. "
                f"Essai gratuit jusqu'au {html.escape(sub.essai_fin or '')}.</p>")


@app.get("/payer")
def payer(t: str) -> RedirectResponse:
    sub = store().by_token(t)
    link = os.environ.get("STRIPE_PAYMENT_LINK")
    if not sub or not link:
        raise HTTPException(404, "Paiement indisponible.")
    qs = urllib.parse.urlencode({"client_reference_id": sub.id, "prefilled_email": sub.email})
    return RedirectResponse(f"{link}?{qs}", status_code=303)


@app.get("/desabonnement", response_class=HTMLResponse)
def desabonnement(t: str) -> HTMLResponse:
    if not store().unsubscribe(t):
        raise HTTPException(404, "Lien invalide.")
    return page("Désabonné", "<h1>Vous êtes désabonné.</h1><p>Vous ne recevrez plus d'emails. "
                "Si vous aviez un abonnement payant, il est aussi à résilier depuis l'email de reçu Stripe.</p>")


@app.post("/stripe/webhook")
async def stripe_webhook(request: Request) -> dict:
    import stripe

    secret = os.environ.get("STRIPE_WEBHOOK_SECRET")
    if not secret:
        raise HTTPException(503, "Webhook non configuré.")
    payload = await request.body()
    try:
        event = stripe.Webhook.construct_event(payload, request.headers.get("stripe-signature", ""), secret)
    except Exception:
        raise HTTPException(400, "Signature invalide.")
    obj = event["data"]["object"]
    if event["type"] == "checkout.session.completed" and obj.get("client_reference_id"):
        store().mark_paid(obj["client_reference_id"], obj.get("customer"))
    elif event["type"] == "customer.subscription.deleted" and obj.get("customer"):
        store().cancel_by_customer(obj["customer"])
    return {"ok": True}


LEGAL = "<p><b>[À COMPLÉTER avant mise en ligne : nom, statut (micro-entreprise), SIRET, adresse, email de contact, hébergeur.]</b></p>"


@app.get("/mentions-legales", response_class=HTMLResponse)
def mentions() -> HTMLResponse:
    return page("Mentions légales", "<h1>Mentions légales</h1>" + LEGAL)


@app.get("/cgv", response_class=HTMLResponse)
def cgv() -> HTMLResponse:
    return page("CGV", f"""<h1>Conditions générales de vente</h1>{LEGAL}
<p>Service : envoi quotidien par email d'une sélection d'avis de marchés publics issus du BOAMP, notés par une
intelligence artificielle selon l'activité déclarée. Offre réservée aux professionnels.</p>
<p>Essai : {TRIAL_DAYS} jours gratuits, sans moyen de paiement. Ensuite {html.escape(PRIX())}, résiliable à tout moment,
sans engagement. Paiement par Stripe.</p>
<p>Limites : les scores et explications sont générés automatiquement à partir du seul résumé de l'avis et peuvent
contenir des erreurs ou omettre des avis pertinents. Ils ne remplacent pas la lecture du dossier de consultation.
Aucune garantie d'obtention de marché.</p>""")


@app.get("/confidentialite", response_class=HTMLResponse)
def confidentialite() -> HTMLResponse:
    return page("Confidentialité", f"""<h1>Politique de confidentialité</h1>{LEGAL}
<p>Données collectées : email professionnel, description d'activité, départements. Finalité : produire et envoyer
le digest. Base légale : exécution du contrat. La description est traitée par un fournisseur d'IA (Anthropic) pour
configurer la veille et noter les avis. Paiement géré par Stripe. Conservation : durée de l'abonnement puis 1 an.
Droits d'accès, de rectification et d'effacement : écrire à l'email de contact ci-dessus. Réclamation : CNIL.</p>""")
