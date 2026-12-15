"""Point d'entrée CLI de l'organisation agentique.

Usage :
    python main.py "Votre tâche ici"
    python main.py -v "Votre tâche ici"      # mode verbeux : trace les agents appelés
    echo "Votre tâche" | python main.py      # lecture depuis stdin

Prérequis : la variable d'environnement ANTHROPIC_API_KEY doit être définie.
"""

from __future__ import annotations

import argparse
import os
import sys

from dotenv import load_dotenv

# Charge le fichier .env s'il existe (sans écraser les variables déjà définies).
load_dotenv()

from orchestrator import Orchestrator  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Organisation agentique : un orchestrateur délègue à des agents spécialisés.",
    )
    parser.add_argument(
        "task",
        nargs="?",
        help="La tâche à accomplir. Si absente, elle est lue depuis l'entrée standard.",
    )
    parser.add_argument(
        "-v",
        "--verbose",
        action="store_true",
        help="Affiche quel agent est appelé à chaque étape.",
    )
    args = parser.parse_args()

    # La tâche : argument positionnel, sinon stdin.
    task = args.task if args.task is not None else sys.stdin.read()
    task = task.strip()
    if not task:
        parser.error("Aucune tâche fournie (argument ou stdin).")

    # Garde-fou : clé API présente ?
    if not os.environ.get("ANTHROPIC_API_KEY"):
        print(
            "Erreur : la variable d'environnement ANTHROPIC_API_KEY n'est pas définie.\n"
            "Définissez-la, par exemple :  export ANTHROPIC_API_KEY=sk-ant-...",
            file=sys.stderr,
        )
        return 1

    def trace(agent_name: str, agent_input: dict) -> None:
        # Un aperçu court de ce qui est transmis à l'agent.
        preview = next(iter(agent_input.values()), "")
        preview = str(preview).replace("\n", " ")
        if len(preview) > 80:
            preview = preview[:77] + "..."
        print(f"  → agent « {agent_name} » appelé : {preview}", file=sys.stderr)

    orchestrator = Orchestrator(on_tool_call=trace if args.verbose else None)

    if args.verbose:
        print("Orchestration en cours...", file=sys.stderr)

    result = orchestrator.run(task)
    print(result)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
