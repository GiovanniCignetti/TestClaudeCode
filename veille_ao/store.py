"""Mémoire des avis déjà envoyés, pour ne jamais renvoyer deux fois le même."""

from __future__ import annotations

import sqlite3
from pathlib import Path


class SeenStore:
    def __init__(self, path: str | Path = "data/veille.sqlite3") -> None:
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(str(path))
        self.db.execute(
            "CREATE TABLE IF NOT EXISTS envoyes (profil TEXT, idweb TEXT, envoye_le TEXT DEFAULT CURRENT_TIMESTAMP,"
            " PRIMARY KEY (profil, idweb))"
        )

    def unseen(self, profile_id: str, idwebs: list[str]) -> set[str]:
        seen = {
            row[0]
            for row in self.db.execute("SELECT idweb FROM envoyes WHERE profil = ?", (profile_id,))
        }
        return {i for i in idwebs if i not in seen}

    def mark(self, profile_id: str, idwebs: list[str]) -> None:
        self.db.executemany(
            "INSERT OR IGNORE INTO envoyes (profil, idweb) VALUES (?, ?)",
            [(profile_id, i) for i in idwebs],
        )
        self.db.commit()
