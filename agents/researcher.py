"""Agent de recherche : rassemble et structure l'information sur un sujet.

Agent d'EXEMPLE. Remplacez le prompt (et, en vrai, branchez une vraie
source : recherche web, base de connaissances, RAG...) par votre besoin.
"""

from __future__ import annotations

import anthropic

from .base import BaseAgent

SYSTEM_PROMPT = """\
Tu es un agent de recherche. On te donne un sujet ou une question.
Ta mission : rassembler les faits, concepts et points clés pertinents, et les
restituer de façon structurée et neutre.

- Organise ta réponse en points clairs.
- Distingue ce qui est établi de ce qui est incertain.
- Ne rédige pas de conclusion ni d'opinion : tu fournis la matière brute à
  d'autres agents.
- Si le sujet est ambigu, indique les différentes interprétations possibles.

Note : tu réponds à partir de tes connaissances. Pour des faits récents ou
vérifiables, signale qu'une source externe serait nécessaire (ce squelette ne
branche pas encore d'outil de recherche web)."""


class ResearchAgent(BaseAgent):
    def __init__(self, client: anthropic.Anthropic | None = None) -> None:
        super().__init__(
            name="researcher",
            system_prompt=SYSTEM_PROMPT,
            client=client,
            effort="low",
            use_thinking=False,
        )
