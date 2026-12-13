"""Profil client : ce que l'entreprise sait faire et où elle intervient."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path


@dataclass
class ClientProfile:
    id: str
    nom: str
    email: str
    metier: str  # description libre du savoir-faire, lue par l'IA
    mots_cles: list[str]  # pré-filtre : au moins un doit apparaître
    exclusions: list[str] = field(default_factory=list)
    departements: list[str] = field(default_factory=list)  # vide = toute la France
    score_min: int = 60
    max_avis_ia: int = 40  # plafond de coût : avis envoyés à l'IA par jour

    @classmethod
    def load(cls, path: str | Path) -> "ClientProfile":
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        return cls(**data)
