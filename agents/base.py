"""BaseAgent : brique commune à tous les agents spécialisés.

Un agent spécialisé = un prompt système + un modèle + un réglage d'effort.
Il reçoit une tâche en texte, fait UN appel à Claude, et renvoie le texte produit.
L'orchestrateur, lui, est le seul à boucler (voir orchestrator.py).
"""

from __future__ import annotations

from typing import Any

import anthropic

# Modèle par défaut. Changez-le ici (ou par agent) si besoin.
DEFAULT_MODEL = "claude-opus-4-8"


class BaseAgent:
    """Agent générique mono-appel.

    Chaque agent spécialisé hérite de cette classe et fournit son propre
    `name` et `system_prompt`. Le reste (appel API, extraction du texte)
    est factorisé ici pour éviter la duplication.
    """

    def __init__(
        self,
        *,
        name: str,
        system_prompt: str,
        client: anthropic.Anthropic | None = None,
        model: str = DEFAULT_MODEL,
        effort: str = "low",
        max_tokens: int = 8000,
        use_thinking: bool = False,
    ) -> None:
        # On réutilise un client partagé s'il est fourni (recommandé) ;
        # sinon on en crée un qui lira ANTHROPIC_API_KEY dans l'environnement.
        self.name = name
        self.system_prompt = system_prompt
        self.client = client or anthropic.Anthropic()
        self.model = model
        self.effort = effort
        self.max_tokens = max_tokens
        # Les sous-agents ont des tâches scopées : par défaut, thinking désactivé
        # pour rester rapides et économiques. Passez use_thinking=True pour un
        # agent qui a besoin de raisonnement multi-étapes.
        self.use_thinking = use_thinking

    def run(self, task: str) -> str:
        """Exécute la tâche et renvoie la réponse textuelle de l'agent."""
        thinking: dict[str, Any] = (
            {"type": "adaptive"} if self.use_thinking else {"type": "disabled"}
        )

        response = self.client.messages.create(
            model=self.model,
            max_tokens=self.max_tokens,
            system=self.system_prompt,
            thinking=thinking,
            output_config={"effort": self.effort},
            messages=[{"role": "user", "content": task}],
        )

        # response.content est une liste de blocs ; on ne garde que le texte.
        return "".join(
            block.text for block in response.content if block.type == "text"
        ).strip()
