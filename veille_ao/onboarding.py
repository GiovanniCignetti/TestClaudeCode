"""Agent d'onboarding : transforme la description libre du client en profil.

C'est ce qui supprime l'appel de découverte : le client décrit son activité
en 2 phrases, Claude en déduit les mots-clés de recherche et les exclusions.
"""

from __future__ import annotations

import json
import re

import anthropic

from agents.base import BaseAgent

from .profile import ClientProfile
from .scorer import DEFAULT_MODEL

SYSTEM_PROMPT = """\
Tu configures une veille d'appels d'offres publics français (BOAMP) pour une
entreprise. À partir de sa description, produis :
- nom : nom court de l'activité (ex. « Bureau d'études photovoltaïque »).
- metier : reformulation claire et factuelle du savoir-faire, de ce que
  l'entreprise NE fait PAS, et de sa taille si elle est donnée (3 phrases max).
- mots_cles : 8 à 15 fragments de mots tels qu'ils apparaissent dans l'objet
  des avis de marché publics (vocabulaire administratif : « maîtrise d'œuvre »,
  « fourniture et pose », « marché de travaux »…). Utilise des racines courtes
  pour couvrir les variantes (« photovolta » couvre photovoltaïque/photovoltaïques).
  Évite les mots trop génériques (« services », « travaux », « prestations »).
- exclusions : 0 à 6 expressions qui signalent à coup sûr un avis hors sujet.
N'invente rien que la description ne permet pas de déduire."""

SCHEMA = {
    "type": "object",
    "properties": {
        "nom": {"type": "string"},
        "metier": {"type": "string"},
        "mots_cles": {"type": "array", "items": {"type": "string"}},
        "exclusions": {"type": "array", "items": {"type": "string"}},
    },
    "required": ["nom", "metier", "mots_cles", "exclusions"],
    "additionalProperties": False,
}

DEPT_RE = re.compile(r"\b(2A|2B|97[1-6]|\d{2})\b", re.IGNORECASE)


def parse_departements(text: str) -> list[str]:
    """« 31, 34 et 2a » -> ['31', '34', '2A'] ; vide = toute la France."""
    seen: list[str] = []
    for d in DEPT_RE.findall(text or ""):
        d = d.upper()
        if d not in seen:
            seen.append(d)
    return seen


class ProfileBuilderAgent(BaseAgent):
    def __init__(self, client: anthropic.Anthropic | None = None, model: str = DEFAULT_MODEL):
        super().__init__(name="onboarding", system_prompt=SYSTEM_PROMPT, client=client,
                         model=model, effort="low", max_tokens=4000)

    def build(self, description: str, email: str, departements: list[str]) -> ClientProfile:
        response = self.client.messages.create(
            model=self.model,
            max_tokens=self.max_tokens,
            system=self.system_prompt,
            output_config={"effort": self.effort, "format": {"type": "json_schema", "schema": SCHEMA}},
            messages=[{"role": "user", "content": f"DESCRIPTION DE L'ENTREPRISE :\n{description[:2000]}"}],
        )
        if response.stop_reason == "refusal":
            raise ValueError("Description refusée par le modèle.")
        text = next((b.text for b in response.content if b.type == "text"), "{}")
        data = json.loads(text)
        mots = [m.strip() for m in data.get("mots_cles", []) if m.strip()][:15]
        if not mots:
            raise ValueError("Impossible de déduire des mots-clés de cette description.")
        return ClientProfile(
            id="",
            nom=data.get("nom", "")[:80] or "Votre activité",
            email=email,
            metier=data.get("metier", description)[:1000],
            mots_cles=mots,
            exclusions=[x.strip() for x in data.get("exclusions", []) if x.strip()][:6],
            departements=departements,
        )
