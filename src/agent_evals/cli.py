"""CLI: `agent-evals run --dataset ... --agent ... --threshold ...`."""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

from .agents import AGENTS
from .dataset import load_dataset
from .runner import run


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="agent-evals")
    sub = parser.add_subparsers(dest="command", required=True)
    p_run = sub.add_parser("run", help="executa um dataset de evals")
    p_run.add_argument("--dataset", required=True)
    p_run.add_argument("--agent", choices=sorted(AGENTS), default="echo")
    p_run.add_argument("--threshold", type=float, default=0.0, help="pass rate mínimo (0 a 1)")
    p_run.add_argument("--output", default="results/report.json")
    args = parser.parse_args(argv)

    report = run(AGENTS[args.agent](), load_dataset(args.dataset))

    out = Path(args.output)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report.to_dict(), ensure_ascii=False, indent=2), encoding="utf-8")

    markdown = report.to_markdown()
    print(markdown)
    if summary := os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(summary, "a", encoding="utf-8") as fh:
            fh.write(markdown)

    if report.pass_rate < args.threshold:
        print(f"Pass rate {report.pass_rate:.0%} abaixo do mínimo {args.threshold:.0%}.")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
