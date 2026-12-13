"""Collecte des avis BOAMP via l'API open data Opendatasoft (sans clé).

Source : DILA, BOAMP — Licence Ouverte / Etalab (réutilisation commerciale
autorisée avec mention de la source et de la date de mise à jour).
"""

from __future__ import annotations

import json
import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass, field
from datetime import date

BASE_URL = "https://boamp-datadila.opendatasoft.com/api/explore/v2.1/catalog/datasets/boamp"
SOURCE_MENTION = "Source : BOAMP, DILA — Licence Ouverte / Etalab"

FIELDS = [
    "idweb", "objet", "nomacheteur", "code_departement", "descripteur_libelle",
    "datelimitereponse", "dateparution", "type_marche", "type_procedure",
    "famille_libelle", "url_avis",
]


@dataclass
class Notice:
    """Un avis de marché, réduit aux champs utiles."""

    idweb: str
    objet: str
    acheteur: str = ""
    departements: list[str] = field(default_factory=list)
    descripteurs: list[str] = field(default_factory=list)
    date_limite: str | None = None
    date_parution: str | None = None
    type_marche: list[str] = field(default_factory=list)
    procedure: str = ""
    famille: str = ""
    url: str = ""

    @classmethod
    def from_record(cls, r: dict) -> "Notice":
        def as_list(v):
            if v is None:
                return []
            return v if isinstance(v, list) else [v]

        idweb = str(r.get("idweb") or "")
        return cls(
            idweb=idweb,
            objet=(r.get("objet") or "").strip(),
            acheteur=(r.get("nomacheteur") or "").strip(),
            departements=[str(d) for d in as_list(r.get("code_departement"))],
            descripteurs=[str(d) for d in as_list(r.get("descripteur_libelle"))],
            date_limite=r.get("datelimitereponse"),
            date_parution=r.get("dateparution"),
            type_marche=[str(t) for t in as_list(r.get("type_marche"))],
            procedure=r.get("type_procedure") or "",
            famille=r.get("famille_libelle") or "",
            url=r.get("url_avis") or f"https://www.boamp.fr/pages/avis/?q=idweb:{idweb}",
        )


def build_query(since: date, until: date | None = None) -> dict[str, str]:
    """Paramètres de requête : avis de marché (pas les résultats) publiés dans l'intervalle."""
    where = f"nature='APPEL_OFFRE' AND dateparution>=date'{since.isoformat()}'"
    if until:
        where += f" AND dateparution<=date'{until.isoformat()}'"
    return {"where": where, "select": ",".join(FIELDS), "order_by": "dateparution desc"}


def _get_json(url: str, retries: int = 4, timeout: float = 60) -> object:
    last: Exception | None = None
    for attempt in range(retries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "veille-ao/0.1"})
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except (urllib.error.URLError, ConnectionError, TimeoutError) as exc:
            last = exc
            time.sleep(2 ** attempt)
    raise RuntimeError(f"BOAMP injoignable après {retries} essais : {last}")


def fetch_notices(since: date, until: date | None = None) -> list[Notice]:
    """Récupère tous les avis de marché publiés depuis `since` (endpoint export, sans pagination)."""
    qs = urllib.parse.urlencode(build_query(since, until))
    data = _get_json(f"{BASE_URL}/exports/json?{qs}")
    if not isinstance(data, list):
        raise RuntimeError(f"Réponse BOAMP inattendue : {str(data)[:200]}")
    return [Notice.from_record(r) for r in data if r.get("idweb")]
