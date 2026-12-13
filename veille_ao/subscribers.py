"""Abonnés en self-service : inscription, essai gratuit, paiement, désinscription.

Cycle de vie : en_attente (email non confirmé) -> essai (14 j) -> actif (payé)
-> resilie. Seuls « essai » (non expiré) et « actif » reçoivent le digest.
"""

from __future__ import annotations

import json
import secrets
import sqlite3
from dataclasses import asdict, dataclass
from datetime import date, timedelta
from pathlib import Path

from .profile import ClientProfile

TRIAL_DAYS = 14


@dataclass
class Subscriber:
    id: str
    email: str
    profile: ClientProfile
    statut: str
    essai_fin: str | None
    token: str
    stripe_customer: str | None


class SubscriberStore:
    def __init__(self, path: str | Path = "data/veille.sqlite3") -> None:
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(str(path), check_same_thread=False)
        self.db.execute(
            """CREATE TABLE IF NOT EXISTS abonnes (
                id TEXT PRIMARY KEY, email TEXT NOT NULL, profil_json TEXT NOT NULL,
                statut TEXT NOT NULL, essai_fin TEXT, token TEXT UNIQUE NOT NULL,
                stripe_customer TEXT, cree_le TEXT DEFAULT CURRENT_TIMESTAMP)"""
        )

    def _row(self, row) -> Subscriber | None:
        if not row:
            return None
        id_, email, pj, statut, fin, token, cust = row
        return Subscriber(id_, email, ClientProfile(**json.loads(pj)), statut, fin, token, cust)

    def _get(self, where: str, arg: str) -> Subscriber | None:
        cur = self.db.execute(
            "SELECT id,email,profil_json,statut,essai_fin,token,stripe_customer FROM abonnes WHERE " + where,
            (arg,),
        )
        return self._row(cur.fetchone())

    def get(self, id_: str) -> Subscriber | None:
        return self._get("id = ?", id_)

    def by_token(self, token: str) -> Subscriber | None:
        return self._get("token = ?", token)

    def create(self, profile: ClientProfile) -> Subscriber:
        id_ = "a_" + secrets.token_hex(6)
        profile.id = id_
        token = secrets.token_urlsafe(24)
        self.db.execute(
            "INSERT INTO abonnes (id,email,profil_json,statut,token) VALUES (?,?,?,?,?)",
            (id_, profile.email, json.dumps(asdict(profile), ensure_ascii=False), "en_attente", token),
        )
        self.db.commit()
        return self.get(id_)  # type: ignore[return-value]

    def _set(self, id_: str, **fields) -> None:
        cols = ", ".join(f"{k} = ?" for k in fields)
        self.db.execute(f"UPDATE abonnes SET {cols} WHERE id = ?", (*fields.values(), id_))
        self.db.commit()

    def confirm(self, token: str, today: date | None = None) -> Subscriber | None:
        """Double opt-in : le clic dans l'email de confirmation démarre l'essai."""
        s = self.by_token(token)
        if s and s.statut == "en_attente":
            fin = (today or date.today()) + timedelta(days=TRIAL_DAYS)
            self._set(s.id, statut="essai", essai_fin=fin.isoformat())
        return self.by_token(token)

    def mark_paid(self, id_: str, stripe_customer: str | None) -> None:
        self._set(id_, statut="actif", stripe_customer=stripe_customer)

    def cancel_by_customer(self, stripe_customer: str) -> None:
        self.db.execute("UPDATE abonnes SET statut='resilie' WHERE stripe_customer = ?", (stripe_customer,))
        self.db.commit()

    def unsubscribe(self, token: str) -> Subscriber | None:
        s = self.by_token(token)
        if s:
            self._set(s.id, statut="resilie")
        return s

    def deliverable(self, today: date | None = None) -> list[Subscriber]:
        today_s = (today or date.today()).isoformat()
        cur = self.db.execute(
            "SELECT id,email,profil_json,statut,essai_fin,token,stripe_customer FROM abonnes "
            "WHERE statut='actif' OR (statut='essai' AND essai_fin >= ?)",
            (today_s,),
        )
        return [self._row(r) for r in cur.fetchall()]  # type: ignore[misc]
