"""Agentes avaliados. Um agente é qualquer objeto com `respond(prompt) -> str`."""

from __future__ import annotations

import os
from typing import Protocol


class Agent(Protocol):
    name: str

    def respond(self, prompt: str) -> str: ...


class EchoAgent:
    """Agente falso, sem custo, para validar o pipeline no CI (dry run)."""

    name = "echo"

    def respond(self, prompt: str) -> str:
        return prompt


class ClaudeAgent:
    """Agente simples sobre a Messages API. Vai ganhar tools e loop agentic."""

    name = "claude"

    def __init__(self, model: str | None = None, system: str | None = None) -> None:
        import anthropic

        self.model = model or os.environ.get("EVAL_MODEL", "claude-sonnet-5-5")
        self.system = system or "Responda de forma curta e direta, em português."
        self._client = anthropic.Anthropic()

    def respond(self, prompt: str) -> str:
        message = self._client.messages.create(
            model=self.model,
            max_tokens=1024,
            system=self.system,
            messages=[{"role": "user", "content": prompt}],
        )
        return "".join(block.text for block in message.content if block.type == "text")


AGENTS = {"echo": EchoAgent, "claude": ClaudeAgent}
