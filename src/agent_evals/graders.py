"""Graders: funções que dão nota a uma resposta do agente.

Cada grader recebe (resposta, esperado) e devolve um `Grade` com score entre 0 e 1.
Novos graders entram no dicionário `GRADERS`.
"""

from __future__ import annotations

import re
from collections.abc import Callable
from dataclasses import dataclass


@dataclass(frozen=True)
class Grade:
    score: float
    reason: str = ""

    @property
    def passed(self) -> bool:
        return self.score >= 1.0


def _norm(text: str) -> str:
    return " ".join(text.lower().split())


def exact_match(output: str, expected: str) -> Grade:
    ok = _norm(output) == _norm(expected)
    return Grade(1.0 if ok else 0.0, "" if ok else "resposta diferente do esperado")


def contains(output: str, expected: str) -> Grade:
    ok = _norm(expected) in _norm(output)
    return Grade(1.0 if ok else 0.0, "" if ok else f"não contém: {expected!r}")


def regex(output: str, expected: str) -> Grade:
    ok = re.search(expected, output, flags=re.IGNORECASE | re.DOTALL) is not None
    return Grade(1.0 if ok else 0.0, "" if ok else f"não casa com /{expected}/")


# TODO: llm_judge (modelo como juiz, com rubrica) e graders de trajetória (tool calls).
GRADERS: dict[str, Callable[[str, str], Grade]] = {
    "exact_match": exact_match,
    "contains": contains,
    "regex": regex,
}
