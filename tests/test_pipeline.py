import json

import pytest

from agent_evals.agents import EchoAgent
from agent_evals.cli import main
from agent_evals.dataset import EvalCase, load_dataset
from agent_evals.graders import contains, exact_match, regex
from agent_evals.runner import run


def test_graders():
    assert exact_match(" Olá  Mundo ", "olá mundo").passed
    assert contains("A capital é Brasília.", "brasília").passed
    assert regex("resposta: 42", r"\b42\b").passed
    assert not contains("Rio de Janeiro", "Brasília").passed


def test_run_echo():
    cases = [EvalCase(id="a", input="x", expected="x", grader="exact_match")]
    report = run(EchoAgent(), cases)
    assert report.pass_rate == 1.0
    assert "1/1" in report.to_markdown()


def test_load_dataset_duplicado(tmp_path):
    p = tmp_path / "d.jsonl"
    line = json.dumps({"id": "a", "input": "x", "expected": "x"})
    p.write_text(f"{line}\n{line}\n", encoding="utf-8")
    with pytest.raises(ValueError):
        load_dataset(p)


def test_cli_threshold(tmp_path):
    out = tmp_path / "r.json"
    assert main(["run", "--dataset", "evals/datasets/smoke.jsonl", "--output", str(out)]) == 0
    assert json.loads(out.read_text())["pass_rate"] == 1.0
    rc = main(
        [
            "run",
            "--dataset",
            "evals/datasets/exemplo.jsonl",
            "--threshold",
            "1",
            "--output",
            str(out),
        ]
    )
    assert rc == 1
