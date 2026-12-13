"""CLI : python -m veille_ao --profil profils/xxx.json [--depuis AAAA-MM-JJ] [--sans-ia] [--envoyer]"""

from __future__ import annotations

import argparse
import sys
from datetime import date, timedelta
from pathlib import Path

from . import boamp, digest, mailer
from .prefilter import prefilter
from .profile import ClientProfile
from .scorer import TenderScorerAgent, score_without_ai
from .store import SeenStore


def run(profile_paths: list[str], since: date, sans_ia: bool, envoyer: bool, out_dir: str,
        db_path: str, notices: list[boamp.Notice] | None = None, scorer=None) -> list[Path]:
    if notices is None:
        notices = boamp.fetch_notices(since)
    print(f"{len(notices)} avis de marché publiés depuis le {since.isoformat()}.")
    store = SeenStore(db_path)
    written: list[Path] = []
    for p in profile_paths:
        profile = ClientProfile.load(p)
        candidates = prefilter(notices, profile)
        fresh = store.unseen(profile.id, [n.idweb for n, _ in candidates])
        candidates = [(n, h) for n, h in candidates if n.idweb in fresh]
        print(f"[{profile.id}] {len(candidates)} avis après pré-filtre.")
        if sans_ia:
            scored = score_without_ai(candidates)
        else:
            scorer = scorer or TenderScorerAgent()
            scored = scorer.score(profile, [n for n, _ in candidates])
        selected = [s for s in scored if s.score >= profile.score_min]
        print(f"[{profile.id}] {len(selected)} avis retenus (score >= {profile.score_min}).")

        today = date.today()
        subj = digest.subject(profile, selected, today)
        text = digest.render_text(profile, selected, today, ai=not sans_ia)
        html = digest.render_html(profile, selected, today, ai=not sans_ia)
        path = mailer.save(out_dir, f"{today.isoformat()}-{profile.id}", text, html)
        written.append(path)
        print(f"[{profile.id}] digest écrit : {path}")

        if envoyer:
            if not mailer.smtp_configured():
                print("SMTP non configuré (SMTP_HOST/USER/PASSWORD/FROM) : rien envoyé.", file=sys.stderr)
            elif selected:
                mailer.send(profile.email, subj, text, html)
                print(f"[{profile.id}] envoyé à {profile.email}")
        if envoyer or not sans_ia:
            store.mark(profile.id, [s.notice.idweb for s in selected])
    return written


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Veille IA des appels d'offres BOAMP")
    ap.add_argument("--profil", action="append", required=True, help="fichier profil JSON (répétable)")
    ap.add_argument("--depuis", type=date.fromisoformat, default=date.today() - timedelta(days=1))
    ap.add_argument("--sans-ia", action="store_true", help="démo gratuite : score par mots-clés, sans Claude")
    ap.add_argument("--envoyer", action="store_true", help="envoie les emails (SMTP requis)")
    ap.add_argument("--sortie", default="out")
    ap.add_argument("--db", default="data/veille.sqlite3")
    a = ap.parse_args(argv)
    try:
        from dotenv import load_dotenv
        load_dotenv()
    except ImportError:
        pass
    run(a.profil, a.depuis, a.sans_ia, a.envoyer, a.sortie, a.db)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
