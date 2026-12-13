"""Agent de scoring : Claude note chaque avis selon le profil du client.

C'est la valeur ajoutée par rapport aux alertes BOAMP gratuites (purement par
mots-clés) : un score de pertinence 0-100 et une explication courte en français.
"""

from __future__ import annotations

import json
import os
from dataclasses import dataclass

import anthropic

from agents.base import BaseAgent

from .boamp import Notice
from .profile import ClientProfile

DEFAULT_MODEL = os.environ.get("VEILLE_MODEL", "claude-opus-5-5")
BATCH_SIZE = 20

SYSTEM_PROMPT = """\
Tu es un consultant expert des marchés publics français. Pour une entreprise
donnée, tu évalues si chaque avis de marché vaut la peine qu'elle y réponde.

Pour chaque avis, donne :
- score : 0 à 100. 80+ = cœur de métier, à regarder aujourd'hui. 60-79 = pertinent
  mais partiel (lot, sous-traitance, cotraitance). <60 = hors sujet ou trop risqué.
- pourquoi : 1 à 2 phrases concrètes en français, factuelles, sans exagérer.
  Mentionne le lot ou la partie concernée si l'avis est plus large que le métier.

Tu ne vois que le résumé de l'avis, pas le dossier de consultation : ne prétends
pas connaître des détails absents. Si l'objet est trop vague, score modéré et dis-le."""

SCHEMA = {
    "type": "object",
    "properties": {
        "evaluations": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "idweb": {"type": "string"},
                    "score": {"type": "integer"},
                    "pourquoi": {"type": "string"},
                },
                "required": ["idweb", "score", "pourquoi"],
                "additionalProperties": False,
            },
        }
    },
    "required": ["evaluations"],
    "additionalProperties": False,
}


@dataclass
class ScoredNotice:
    notice: Notice
    score: int
    pourquoi: str


def _notice_payload(n: Notice) -> dict:
    return {
        "idweb": n.idweb,
        "objet": n.objet[:800],
        "acheteur": n.acheteur,
        "departements": n.departements,
        "descripteurs": n.descripteurs,
        "type_marche": n.type_marche,
        "date_limite": n.date_limite,
    }


class TenderScorerAgent(BaseAgent):
    def __init__(self, client: anthropic.Anthropic | None = None, model: str = DEFAULT_MODEL):
        super().__init__(
            name="scorer", system_prompt=SYSTEM_PROMPT, client=client,
            model=model, effort="low", max_tokens=16000,
        )

    def score(self, profile: ClientProfile, notices: list[Notice]) -> list[ScoredNotice]:
        by_id = {n.idweb: n for n in notices}
        results: list[ScoredNotice] = []
        for i in range(0, len(notices), BATCH_SIZE):
            batch = notices[i : i + BATCH_SIZE]
            task = (
                f"ENTREPRISE : {profile.nom}\nSAVOIR-FAIRE : {profile.metier}\n"
                f"ZONE : {', '.join(profile.departements) or 'France entière'}\n\n"
                "AVIS À ÉVALUER (JSON) :\n"
                + json.dumps([_notice_payload(n) for n in batch], ensure_ascii=False)
            )
            response = self.client.messages.create(
                model=self.model,
                max_tokens=self.max_tokens,
                system=self.system_prompt,
                output_config={
                    "effort": self.effort,
                    "format": {"type": "json_schema", "schema": SCHEMA},
                },
                messages=[{"role": "user", "content": task}],
            )
            if response.stop_reason == "refusal":
                continue
            text = next((b.text for b in response.content if b.type == "text"), "{}")
            for ev in json.loads(text).get("evaluations", []):
                n = by_id.get(str(ev.get("idweb")))
                if n is not None:
                    score = max(0, min(100, int(ev.get("score", 0))))
                    results.append(ScoredNotice(n, score, str(ev.get("pourquoi", "")).strip()))
        results.sort(key=lambda s: s.score, reverse=True)
        return results


def score_without_ai(candidates: list[tuple[Notice, list[str]]]) -> list[ScoredNotice]:
    """Mode démo/gratuit : score basé sur le nombre de mots-clés trouvés."""
    out = [
        ScoredNotice(n, min(100, 50 + 15 * len(hits)), "Mots-clés trouvés : " + ", ".join(hits))
        for n, hits in candidates
    ]
    out.sort(key=lambda s: s.score, reverse=True)
    return out
