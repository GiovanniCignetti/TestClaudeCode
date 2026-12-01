"""Orchestrateur : l'agent principal qui pilote les agents spécialisés.

Pattern "coordinator-workers" :
- chaque agent spécialisé est exposé à Claude comme un OUTIL ;
- l'orchestrateur (Claude) décide lui-même quel agent appeler, dans quel ordre,
  et combien de fois, en fonction de la tâche de l'utilisateur ;
- le SDK (`tool_runner`) gère automatiquement la boucle
  « appel -> exécution de l'outil -> renvoi du résultat » jusqu'à la réponse finale.

Pour ajouter un agent : instanciez-le dans __init__, puis ajoutez une fonction
`@beta_tool` correspondante dans _build_tools().
"""

from __future__ import annotations

from typing import Callable

import anthropic
from anthropic import beta_tool

from agents import AnalystAgent, ResearchAgent, WriterAgent

DEFAULT_MODEL = "claude-opus-4-8"

ORCHESTRATOR_SYSTEM = """\
Tu es l'orchestrateur d'une petite organisation d'agents IA. Tu ne fais pas le
travail toi-même : tu le délègues aux agents spécialisés disponibles comme outils.

Agents disponibles :
- research : rassemble des informations factuelles sur un sujet.
- analyze  : analyse de la matière brute et en tire des conclusions/recommandations.
- write    : met en forme un livrable final clair pour l'utilisateur.

Méthode :
1. Décompose la demande de l'utilisateur en étapes.
2. Appelle les agents dans l'ordre qui a du sens (souvent research -> analyze -> write),
   mais adapte-toi : saute ou répète une étape selon le besoin réel.
3. Chaque agent a son propre contexte : donne-lui dans ton appel TOUT ce dont il a
   besoin (ne suppose pas qu'il voit la conversation).
4. Quand tu as de quoi répondre, produis la réponse finale pour l'utilisateur.

Reste efficace : ne délègue que ce qui est utile."""


class Orchestrator:
    def __init__(
        self,
        client: anthropic.Anthropic | None = None,
        model: str = DEFAULT_MODEL,
        on_tool_call: Callable[[str, dict], None] | None = None,
    ) -> None:
        # Un seul client partagé par tous les agents (meilleur pour le cache, etc.).
        self.client = client or anthropic.Anthropic()
        self.model = model
        # Callback optionnel pour tracer quel agent est appelé (mode verbeux CLI).
        self.on_tool_call = on_tool_call

        # Les agents spécialisés.
        self.researcher = ResearchAgent(client=self.client)
        self.analyst = AnalystAgent(client=self.client)
        self.writer = WriterAgent(client=self.client)

        self.tools = self._build_tools()

    def _build_tools(self) -> list:
        """Expose chaque agent comme un outil que l'orchestrateur peut appeler."""
        researcher = self.researcher
        analyst = self.analyst
        writer = self.writer

        @beta_tool
        def research(topic: str) -> str:
            """Recherche et rassemble des informations factuelles sur un sujet.

            Args:
                topic: Le sujet ou la question à documenter.
            """
            return researcher.run(topic)

        @beta_tool
        def analyze(material: str) -> str:
            """Analyse de la matière brute et en tire conclusions et recommandations.

            Args:
                material: Les faits, notes ou données à analyser, avec l'objectif visé.
            """
            return analyst.run(material)

        @beta_tool
        def write(brief: str) -> str:
            """Rédige le livrable final, clair et structuré, pour l'utilisateur.

            Args:
                brief: Le contenu à mettre en forme + le public/format cible.
            """
            return writer.run(brief)

        return [research, analyze, write]

    def run(self, task: str) -> str:
        """Lance l'orchestration pour une tâche utilisateur et renvoie la réponse finale."""
        runner = self.client.beta.messages.tool_runner(
            model=self.model,
            max_tokens=16000,
            system=ORCHESTRATOR_SYSTEM,
            thinking={"type": "adaptive"},
            output_config={"effort": "high"},
            tools=self.tools,
            messages=[{"role": "user", "content": task}],
        )

        final_message = None
        for message in runner:
            final_message = message
            if self.on_tool_call:
                for block in message.content:
                    if block.type == "tool_use":
                        self.on_tool_call(block.name, block.input)

        if final_message is None:
            return ""
        return "".join(
            block.text for block in final_message.content if block.type == "text"
        ).strip()
