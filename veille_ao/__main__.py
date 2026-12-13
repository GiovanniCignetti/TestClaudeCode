"""CLI de la veille.

  python -m veille_ao --profil profils/xxx.json [--depuis AAAA-MM-JJ] [--sans-ia] [--envoyer]
  python -m veille_ao --abonnes [--envoyer]     # tous les abonnés self-service actifs ou en essai
"""

from __future__ import annotations

import argparse
import os
import sys
from datetime import date, timedelta
from pathlib import Path

from . import boamp, digest, mailer
from .prefilter import prefilter
from .profile import ClientProfile
from .scorer import ScoredNotice, TenderScorerAgent, score_without_ai
from .store import SeenStore
from .subscribers import SubscriberStore


def select(profile: ClientProfile, notices: list[boamp.Notice], store: SeenStore,
           sans_ia: bool, scorer) -> list[ScoredNotice]:
    candidates = prefilter(notices, profile)
    fresh = store.unseen(profile.id, [n.idweb for n, _ in candidates])
    candidates = [(n, h) for n, h in candidates if n.idweb in fresh]
    print(f"[{profile.id}] {len(candidates)} avis après pré-filtre.")
    if not candidates:
        return []
    scored = score_without_ai(candidates) if sans_ia else scorer.score(profile, [n for n, _ in candidates])
    selected = [s for s in scored if s.score >= profile.score_min]
    for s in scored:  # journal complet, pour vérifier ce que l'IA écarte
        mark = "+" if s.score >= profile.score_min else "-"
        print(f"  {mark} {s.score:3d} {s.notice.idweb} {s.notice.objet[:70]} | {s.pourquoi[:120]}")
    print(f"[{profile.id}] {len(selected)} avis retenus (score >= {profile.score_min}).")
    return selected


def deliver(profile: ClientProfile, selected: list[ScoredNotice], sans_ia: bool, envoyer: bool,
            out_dir: str, links: dict[str, str] | None = None) -> Path:
    today = date.today()
    subj = digest.subject(profile, selected, today)
    text = digest.render_text(profile, selected, today, ai=not sans_ia, links=links)
    html = digest.render_html(profile, selected, today, ai=not sans_ia, links=links)
    path = mailer.save(out_dir, f"{today.isoformat()}-{profile.id}", text, html)
    print(f"[{profile.id}] digest écrit : {path}")
    if envoyer and selected:
        if not mailer.smtp_configured():
            print("SMTP non configuré (SMTP_HOST/USER/PASSWORD/FROM) : rien envoyé.", file=sys.stderr)
        else:
            mailer.send(profile.email, subj, text, html)
            print(f"[{profile.id}] envoyé à {profile.email}")
    return path


def run(profile_paths: list[str], since: date, sans_ia: bool, envoyer: bool, out_dir: str,
        db_path: str, notices: list[boamp.Notice] | None = None, scorer=None,
        abonnes: bool = False) -> list[Path]:
    if notices is None:
        notices = boamp.fetch_notices(since)
    print(f"{len(notices)} avis de marché publiés depuis le {since.isoformat()}.")
    store = SeenStore(db_path)
    if not sans_ia and scorer is None:
        scorer = TenderScorerAgent()

    jobs: list[tuple[ClientProfile, dict[str, str] | None]] = [(ClientProfile.load(p), None) for p in profile_paths]
    if abonnes:
        public = os.environ.get("PUBLIC_URL", "http://localhost:8000").rstrip("/")
        for sub in SubscriberStore(db_path).deliverable():
            links = {"desabonnement": f"{public}/desabonnement?t={sub.token}"}
            if sub.statut == "essai":
                links |= {"payer": f"{public}/payer?t={sub.token}", "essai_fin": sub.essai_fin or ""}
            jobs.append((sub.profile, links))

    written: list[Path] = []
    for profile, links in jobs:
        selected = select(profile, notices, store, sans_ia, scorer)
        written.append(deliver(profile, selected, sans_ia, envoyer, out_dir, links))
        if envoyer or not sans_ia:
            store.mark(profile.id, [s.notice.idweb for s in selected])
    return written


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Veille IA des appels d'offres BOAMP")
    ap.add_argument("--profil", action="append", default=[], help="fichier profil JSON (répétable)")
    ap.add_argument("--abonnes", action="store_true", help="traite aussi les abonnés self-service")
    ap.add_argument("--depuis", type=date.fromisoformat, default=date.today() - timedelta(days=1))
    ap.add_argument("--sans-ia", action="store_true", help="démo gratuite : score par mots-clés, sans Claude")
    ap.add_argument("--envoyer", action="store_true", help="envoie les emails (SMTP requis)")
    ap.add_argument("--sortie", default="out")
    ap.add_argument("--db", default="data/veille.sqlite3")
    a = ap.parse_args(argv)
    if not a.profil and not a.abonnes:
        ap.error("donnez au moins un --profil ou --abonnes")
    try:
        from dotenv import load_dotenv
        load_dotenv()
    except ImportError:
        pass
    run(a.profil, a.depuis, a.sans_ia, a.envoyer, a.sortie, a.db, abonnes=a.abonnes)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
