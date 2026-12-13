"""Mise en forme du digest quotidien (HTML pour l'email + texte brut)."""

from __future__ import annotations

import html
from datetime import date

from .boamp import SOURCE_MENTION
from .profile import ClientProfile
from .scorer import ScoredNotice

KEYWORD_NOTICE = "Mode démo : tri par mots-clés uniquement, sans analyse IA."
AI_NOTICE = (
    "Scores et explications générés par une IA à partir du seul résumé de l'avis : "
    "vérifiez toujours le dossier de consultation avant de répondre."
)


def _deadline(s: str | None) -> str:
    return s[:10] if s else "non précisée"


def subject(profile: ClientProfile, items: list[ScoredNotice], day: date) -> str:
    return f"{len(items)} appel(s) d'offres pour {profile.nom} — {day.strftime('%d/%m/%Y')}"


def render_text(profile: ClientProfile, items: list[ScoredNotice], day: date, ai: bool = True,
                links: dict[str, str] | None = None) -> str:
    lines = [subject(profile, items, day), ""]
    if not items:
        lines.append("Aucun nouvel avis pertinent aujourd'hui.")
    for s in items:
        n = s.notice
        lines += [
            f"[{s.score}/100] {n.objet[:160]}",
            f"  Acheteur : {n.acheteur} ({', '.join(n.departements)}) — date limite : {_deadline(n.date_limite)}",
            f"  Pourquoi : {s.pourquoi}",
            f"  {n.url}",
            "",
        ]
    lines += ["—", AI_NOTICE if ai else KEYWORD_NOTICE, SOURCE_MENTION]
    links = links or {}
    if links.get("payer"):
        lines.append(f"Votre essai gratuit se termine le {links.get('essai_fin', '')}. Continuer : {links['payer']}")
    if links.get("desabonnement"):
        lines.append(f"Se désabonner : {links['desabonnement']}")
    return "\n".join(lines)


def render_html(profile: ClientProfile, items: list[ScoredNotice], day: date, ai: bool = True,
                links: dict[str, str] | None = None) -> str:
    e = html.escape
    links = links or {}
    rows = []
    for s in items:
        n = s.notice
        color = "#1a7f37" if s.score >= 80 else "#9a6700"
        rows.append(
            f"""<tr><td style="padding:12px 0;border-bottom:1px solid #eee">
<div style="font-weight:600;color:{color}">{s.score}/100</div>
<div style="font-size:16px;margin:4px 0"><a href="{e(n.url)}">{e(n.objet[:200])}</a></div>
<div style="color:#555;font-size:13px">{e(n.acheteur)} · {e(', '.join(n.departements))} · date limite {e(_deadline(n.date_limite))}</div>
<div style="font-size:14px;margin-top:6px">{e(s.pourquoi)}</div></td></tr>"""
        )
    footer_parts = []
    if links.get("payer"):
        footer_parts.append(
            f'Votre essai gratuit se termine le {e(links.get("essai_fin", ""))}. '
            f'<a href="{e(links["payer"])}">Continuer l\'abonnement</a>'
        )
    footer_parts.append(
        f'<a href="{e(links["desabonnement"])}">Se désabonner en un clic</a>' if links.get("desabonnement")
        else "Pour vous désabonner, répondez « stop » à cet email."
    )
    footer = "<br>".join(footer_parts)
    body = "".join(rows) or "<tr><td>Aucun nouvel avis pertinent aujourd'hui.</td></tr>"
    return f"""<!DOCTYPE html><html lang="fr"><body style="font-family:system-ui,sans-serif;max-width:640px;margin:auto;color:#1f2328">
<h2 style="margin-bottom:4px">{e(subject(profile, items, day))}</h2>
<p style="color:#555;margin-top:0">Sélection triée par pertinence pour votre activité.</p>
<table style="width:100%;border-collapse:collapse">{body}</table>
<p style="color:#777;font-size:12px;margin-top:24px">{e(AI_NOTICE if ai else KEYWORD_NOTICE)}<br>{e(SOURCE_MENTION)}<br>
{footer}</p></body></html>"""
