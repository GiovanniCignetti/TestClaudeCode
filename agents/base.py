"""BaseAgent : brique commune à tous les agents spécialisés.

Un agent spécialisé = un prompt système + un modèle + un réglage d'effort.
Il reçoit une tâche en texte, fait UN appel à un LLM, et renvoie le texte produit.
L'orchestrateur, lui, est le seul à boucler (voir orchestrator.py).

Deux backends possibles, choisis via la variable d'environnement LLM_BACKEND :
- "anthropic" (défaut) : API Claude, comportement d'origine ;
- "local" : un modèle local exposé par une API compatible OpenAI
  (Ollama, llama.cpp server, vLLM, LM Studio...), par exemple sur un VPS.
"""

from __future__ import annotations

import os
from typing import Any

import anthropic
import httpx

# Modèle par défaut. Changez-le ici (ou par agent) si besoin.
DEFAULT_MODEL = "claude-opus-4-8"

# Réglages du backend local (lus dans l'environnement / le fichier .env).
DEFAULT_LOCAL_BASE_URL = "http://localhost:11434/v1"  # Ollama
DEFAULT_LOCAL_MODEL = "llama3.1"
DEFAULT_LOCAL_TIMEOUT = 300.0  # secondes : un modèle local sur CPU peut être lent


def get_backend(backend: str | None = None) -> str:
    """Renvoie le backend configuré : "anthropic" (défaut) ou "local"."""
    if backend is None:
        backend = os.environ.get("LLM_BACKEND", "anthropic")
    backend = backend.strip().lower()
    if backend not in ("anthropic", "local"):
        raise ValueError(
            f"LLM_BACKEND={backend!r} invalide : utilisez 'anthropic' ou 'local'."
        )
    return backend


class BaseAgent:
    """Agent générique mono-appel.

    Chaque agent spécialisé hérite de cette classe et fournit son propre
    `name` et `system_prompt`. Le reste (appel au LLM, extraction du texte)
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
        backend: str | None = None,
    ) -> None:
        self.name = name
        self.system_prompt = system_prompt
        self.effort = effort
        self.max_tokens = max_tokens
        # Les sous-agents ont des tâches scopées : par défaut, thinking désactivé
        # pour rester rapides et économiques. Passez use_thinking=True pour un
        # agent qui a besoin de raisonnement multi-étapes.
        self.use_thinking = use_thinking
        self.backend = get_backend(backend)

        if self.backend == "local":
            # Backend local : API compatible OpenAI (/v1/chat/completions).
            self.client = None
            self.model = os.environ.get("LOCAL_LLM_MODEL", DEFAULT_LOCAL_MODEL)
            self.base_url = os.environ.get(
                "LOCAL_LLM_BASE_URL", DEFAULT_LOCAL_BASE_URL
            ).rstrip("/")
            self.api_key = os.environ.get("LOCAL_LLM_API_KEY", "")
            self.timeout = float(
                os.environ.get("LOCAL_LLM_TIMEOUT", DEFAULT_LOCAL_TIMEOUT)
            )
        else:
            # On réutilise un client partagé s'il est fourni (recommandé) ;
            # sinon on en crée un qui lira ANTHROPIC_API_KEY dans l'environnement.
            self.client = client or anthropic.Anthropic()
            self.model = model

    def run(self, task: str) -> str:
        """Exécute la tâche et renvoie la réponse textuelle de l'agent."""
        if self.backend == "local":
            return self._run_local(task)
        return self._run_anthropic(task)

    def _run_anthropic(self, task: str) -> str:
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

    def _run_local(self, task: str) -> str:
        # effort / thinking sont propres à Claude : ignorés ici.
        headers = {"Authorization": f"Bearer {self.api_key}"} if self.api_key else {}
        try:
            response = httpx.post(
                f"{self.base_url}/chat/completions",
                headers=headers,
                timeout=self.timeout,
                json={
                    "model": self.model,
                    "max_tokens": self.max_tokens,
                    "messages": [
                        {"role": "system", "content": self.system_prompt},
                        {"role": "user", "content": task},
                    ],
                },
            )
            response.raise_for_status()
        except httpx.HTTPError as exc:
            raise RuntimeError(
                f"Agent {self.name} : échec de l'appel au LLM local "
                f"({self.base_url}, modèle {self.model}) : {exc}"
            ) from exc

        try:
            content = response.json()["choices"][0]["message"]["content"]
        except (ValueError, KeyError, IndexError, TypeError) as exc:
            raise RuntimeError(f"Agent {self.name} : réponse locale invalide") from exc
        if not isinstance(content, str) or not content.strip():
            raise RuntimeError(f"Agent {self.name} : réponse locale sans texte")
        return content.strip()
