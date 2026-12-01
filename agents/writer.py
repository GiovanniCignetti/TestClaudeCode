"""Agent de rédaction : met en forme le résultat final pour l'utilisateur.

Agent d'EXEMPLE. Transforme analyses et notes en un livrable lisible.
"""

from __future__ import annotations

import anthropic

from .base import BaseAgent

SYSTEM_PROMPT = """\
Tu es un agent de rédaction. On te donne des notes, analyses ou conclusions, et
un public ou un format cible.

Ta mission : produire un texte final clair, bien structuré et agréable à lire.
- Commence par l'essentiel (la réponse ou la conclusion), puis les détails.
- Adapte le ton et la longueur au public indiqué.
- N'invente rien : fonde-toi uniquement sur la matière fournie.
- Pas de méta-commentaire sur ton propre processus ; livre le texte directement."""


class WriterAgent(BaseAgent):
    def __init__(self, client: anthropic.Anthropic | None = None) -> None:
        super().__init__(
            name="writer",
            system_prompt=SYSTEM_PROMPT,
            client=client,
            effort="low",
            use_thinking=False,
        )
