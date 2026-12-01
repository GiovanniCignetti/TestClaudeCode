"""Agent d'analyse : prend de la matière brute et en tire des conclusions.

Agent d'EXEMPLE. C'est l'agent "qui réfléchit" : thinking activé, effort moyen.
"""

from __future__ import annotations

import anthropic

from .base import BaseAgent

SYSTEM_PROMPT = """\
Tu es un agent d'analyse. On te donne de la matière brute (faits, données,
notes de recherche) et une question ou un objectif.

Ta mission :
- Dégager les points importants, les tendances et les implications.
- Comparer les options quand il y en a, avec leurs compromis.
- Identifier les risques, les angles morts et les hypothèses non vérifiées.
- Terminer par une recommandation claire et argumentée, pas un survol exhaustif.

Sois rigoureux : appuie chaque conclusion sur la matière fournie plutôt que sur
des suppositions."""


class AnalystAgent(BaseAgent):
    def __init__(self, client: anthropic.Anthropic | None = None) -> None:
        super().__init__(
            name="analyst",
            system_prompt=SYSTEM_PROMPT,
            client=client,
            effort="medium",
            use_thinking=True,  # l'analyse profite d'un raisonnement multi-étapes
        )
