"""Executa (caso x repetição) contra um agente, em paralelo, e coleta resultados e erros."""

from __future__ import annotations

import time
import traceback
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict
from typing import Any

from .agentes import Agente
from .dataset import Caso
from .exemplo.loja import Loja
from .graders import Juiz, avaliar
from .precos import custo_usd

# Status em que o modelo não concluiu a tarefa. Contam como falha do modelo.
STATUS_INCOMPLETOS = {"truncado", "max_passos", "recusa"}


def _erro(base: dict[str, Any], etapa: str, exc: Exception) -> dict[str, Any]:
    detalhe = {
        "etapa": etapa,
        "tipo": type(exc).__name__,
        "mensagem": str(exc),
        "trace": traceback.format_exc(),
    }
    return {**base, "erro": detalhe}


def _executar_um(agente: Agente, juiz: Juiz | None, caso: Caso, rep: int) -> dict[str, Any]:
    """Uma tentativa. Devolve uma linha de resultado ou uma linha de erro de infraestrutura."""
    base = {"caso": caso.id, "rep": rep, "tags": caso.tags}
    inicio = time.perf_counter()
    try:
        # Ambiente novo por tentativa: nenhum estado vaza de um caso para outro.
        execucao = agente.executar(caso.entrada, Loja(), caso)
    except Exception as exc:  # falha de API, timeout, bug no agente
        return _erro(base, "agente", exc)

    verificacoes = []
    try:
        for v in caso.verificacoes:
            nota = avaliar(caso.entrada, execucao, v, juiz)
            verificacoes.append(
                {
                    "tipo": v["tipo"],
                    "passou": nota.passou,
                    "pulada": nota.pulada,
                    "motivo": nota.motivo,
                    "definicao": v,
                }  # fmt: skip
            )
    except Exception as exc:  # falha do grader não é nota zero para o modelo
        return _erro(base, "grader", exc)

    avaliadas = [v for v in verificacoes if not v["pulada"]]
    incompleto = execucao.status in STATUS_INCOMPLETOS
    uso = asdict(execucao.uso)
    return {
        **base,
        "passou": bool(avaliadas) and all(v["passou"] for v in avaliadas) and not incompleto,
        "status": execucao.status,
        "verificacoes": verificacoes,
        "resposta": execucao.resposta,
        "chamadas": [asdict(c) for c in execucao.chamadas],
        "estado_final": execucao.estado_final,
        "modelo": execucao.modelo,
        "uso": uso,
        "custo_usd": custo_usd(execucao.modelo, uso),
        "latencia_modelo_s": round(execucao.latencia_modelo_s, 3),
        "duracao_total_s": round(time.perf_counter() - inicio, 3),
        "transcricao": execucao.transcricao,
    }


def executar(
    agente: Agente,
    casos: list[Caso],
    juiz: Juiz | None = None,
    repeticoes: int = 1,
    paralelismo: int = 4,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Devolve (resultados, erros). Erros de infraestrutura ficam fora dos resultados."""
    tarefas = [(caso, rep) for caso in casos for rep in range(repeticoes)]
    with ThreadPoolExecutor(max_workers=max(1, paralelismo)) as pool:
        linhas = list(pool.map(lambda t: _executar_um(agente, juiz, *t), tarefas))
    resultados = [linha for linha in linhas if "erro" not in linha]
    erros = [linha for linha in linhas if "erro" in linha]
    return resultados, erros
