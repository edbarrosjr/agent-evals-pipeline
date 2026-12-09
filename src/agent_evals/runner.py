"""Executa um dataset contra um agente e consolida o resultado."""

from __future__ import annotations

import time
from dataclasses import asdict, dataclass

from .agents import Agent
from .dataset import EvalCase
from .graders import GRADERS


@dataclass
class CaseResult:
    id: str
    passed: bool
    score: float
    reason: str
    output: str
    latency_s: float
    tags: list[str]


@dataclass
class RunReport:
    agent: str
    total: int
    passed: int
    results: list[CaseResult]

    @property
    def pass_rate(self) -> float:
        return self.passed / self.total if self.total else 0.0

    def to_dict(self) -> dict:
        return {
            "agent": self.agent,
            "total": self.total,
            "passed": self.passed,
            "pass_rate": round(self.pass_rate, 4),
            "results": [asdict(r) for r in self.results],
        }

    def to_markdown(self) -> str:
        lines = [
            f"## Evals: {self.agent}",
            "",
            f"**{self.passed}/{self.total} casos passaram ({self.pass_rate:.0%})**",
            "",
            "| Caso | Resultado | Motivo |",
            "| --- | --- | --- |",
        ]
        for r in self.results:
            lines.append(f"| `{r.id}` | {'✅' if r.passed else '❌'} | {r.reason} |")
        return "\n".join(lines) + "\n"


def run(agent: Agent, cases: list[EvalCase]) -> RunReport:
    results: list[CaseResult] = []
    for case in cases:
        grader = GRADERS[case.grader]
        start = time.perf_counter()
        output = agent.respond(case.input)
        latency = time.perf_counter() - start
        grade = grader(output, case.expected)
        results.append(
            CaseResult(
                id=case.id,
                passed=grade.passed,
                score=grade.score,
                reason=grade.reason,
                output=output,
                latency_s=round(latency, 3),
                tags=case.tags,
            )
        )
    return RunReport(
        agent=agent.name,
        total=len(results),
        passed=sum(r.passed for r in results),
        results=results,
    )
