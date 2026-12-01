"""Package des agents spécialisés.

Chaque agent hérite de BaseAgent et expose une méthode run(task) -> str.
Pour ajouter un agent : créez un fichier, sous-classez BaseAgent avec son
prompt système, puis exposez-le à l'orchestrateur dans orchestrator.py.
"""

from .analyst import AnalystAgent
from .base import BaseAgent
from .researcher import ResearchAgent
from .writer import WriterAgent

__all__ = ["BaseAgent", "ResearchAgent", "AnalystAgent", "WriterAgent"]
