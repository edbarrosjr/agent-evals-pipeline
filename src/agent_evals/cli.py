"""CLI do pipeline: `agent-evals rodar` e `agent-evals comparar`."""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

from . import relatorio
from .agentes import AGENTES
from .dataset import carregar
from .graders import Juiz
from .runner import executar


def _publicar(texto: str) -> None:
    print(texto)
    if destino := os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(destino, "a", encoding="utf-8") as fh:
            fh.write(texto + "\n")


def _rodar(args: argparse.Namespace) -> int:
    casos = carregar(args.dataset)
    agente = AGENTES[args.agente]()
    juiz = Juiz() if args.juiz else None

    resultados, erros = executar(agente, casos, juiz, args.repeticoes, args.paralelismo)
    meta = {
        "agente": agente.nome,
        "dataset": str(args.dataset),
        "casos": len(casos),
        "repeticoes": args.repeticoes,
        "juiz": juiz.modelo if juiz else None,
    }
    resumo = relatorio.resumir(resultados, erros, meta)

    saida = Path(args.saida)
    saida.mkdir(parents=True, exist_ok=True)
    # As transcrições completas vão para um arquivo à parte, uma por tentativa.
    with open(saida / "transcricoes.jsonl", "w", encoding="utf-8") as fh:
        for linha in resultados:
            registro = {k: linha[k] for k in ("caso", "rep", "transcricao")}
            fh.write(json.dumps(registro, ensure_ascii=False) + "\n")
    enxutos = [{k: v for k, v in linha.items() if k != "transcricao"} for linha in resultados]
    (saida / "relatorio.json").write_text(
        json.dumps(
            {"resumo": resumo, "resultados": enxutos, "erros": erros},
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )
    _publicar(relatorio.markdown(resumo, resultados, erros))

    codigo = 0
    taxa, taxa_erros = resumo["geral"]["taxa"], resumo["erros"]["taxa"]
    if args.minimo is not None and taxa < args.minimo:
        _publicar(f"❌ Taxa de aprovação {taxa:.0%} abaixo do mínimo de {args.minimo:.0%}.")
        codigo = 1
    if args.maximo is not None and taxa > args.maximo:
        _publicar(f"❌ Taxa de aprovação {taxa:.0%} acima do máximo de {args.maximo:.0%}.")
        codigo = 1
    if taxa_erros > args.max_erros:
        _publicar(
            f"❌ {taxa_erros:.0%} das tentativas deram erro de infraestrutura "
            f"(máximo {args.max_erros:.0%}). O resultado não é confiável."
        )
        codigo = 1
    return codigo


def _comparar(args: argparse.Namespace) -> int:
    base = json.loads(Path(args.base).read_text(encoding="utf-8"))
    novo = json.loads(Path(args.novo).read_text(encoding="utf-8"))
    comparacao = relatorio.comparar(base, novo)
    _publicar(relatorio.markdown_comparacao(comparacao))
    if -comparacao["delta"] > args.queda_maxima:
        _publicar(
            f"❌ A taxa de aprovação caiu {-comparacao['delta']:.0%} "
            f"(máximo {args.queda_maxima:.0%})."
        )
        return 1
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="agent-evals", description=__doc__)
    sub = parser.add_subparsers(dest="comando", required=True)

    rodar = sub.add_parser("rodar", help="executa um dataset contra um agente")
    rodar.add_argument("--dataset", required=True)
    rodar.add_argument("--agente", choices=sorted(AGENTES), default="oraculo")
    rodar.add_argument("--repeticoes", type=int, default=1, help="tentativas por caso")
    rodar.add_argument("--paralelismo", type=int, default=4)
    rodar.add_argument("--juiz", action="store_true", help="liga as verificações com LLM juiz")
    rodar.add_argument("--minimo", type=float, help="falha se a taxa ficar abaixo (0 a 1)")
    rodar.add_argument("--maximo", type=float, help="falha se a taxa ficar acima (0 a 1)")
    rodar.add_argument("--max-erros", type=float, default=0.1, dest="max_erros",
                       help="fração máxima de erros de infraestrutura (padrão 0.1)")  # fmt: skip
    rodar.add_argument("--saida", default="results")
    rodar.set_defaults(func=_rodar)

    comparar = sub.add_parser("comparar", help="compara dois relatórios")
    comparar.add_argument("base")
    comparar.add_argument("novo")
    comparar.add_argument("--queda-maxima", type=float, default=0.05, dest="queda_maxima")
    comparar.set_defaults(func=_comparar)

    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
