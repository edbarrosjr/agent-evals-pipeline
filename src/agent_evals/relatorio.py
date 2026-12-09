"""Agrega os resultados, gera o resumo em Markdown e compara duas execuções."""

from __future__ import annotations

import math
import statistics
from collections import defaultdict
from typing import Any


def wilson(passaram: int, total: int, z: float = 1.96) -> tuple[float, float]:
    """Intervalo de confiança de 95% (Wilson) para uma taxa de aprovação."""
    if total == 0:
        return (0.0, 0.0)
    p = passaram / total
    denominador = 1 + z**2 / total
    centro = (p + z**2 / (2 * total)) / denominador
    margem = z * math.sqrt(p * (1 - p) / total + z**2 / (4 * total**2)) / denominador
    return (max(0.0, centro - margem), min(1.0, centro + margem))


def _taxa(linhas: list[dict[str, Any]]) -> dict[str, Any]:
    total = len(linhas)
    passaram = sum(1 for linha in linhas if linha["passou"])
    baixo, alto = wilson(passaram, total)
    return {
        "passaram": passaram,
        "total": total,
        "taxa": round(passaram / total, 4) if total else 0.0,
        "ic95": [round(baixo, 4), round(alto, 4)],
    }


def _percentil(valores: list[float], q: float) -> float:
    ordenados = sorted(valores)
    return ordenados[min(len(ordenados) - 1, math.ceil(q * len(ordenados)) - 1)]


def resumir(
    resultados: list[dict[str, Any]], erros: list[dict[str, Any]], meta: dict[str, Any]
) -> dict[str, Any]:
    por_tag: dict[str, list] = defaultdict(list)
    por_caso: dict[str, list] = defaultdict(list)
    por_verificacao: dict[str, list] = defaultdict(list)
    for linha in resultados:
        por_caso[linha["caso"]].append(linha)
        for tag in linha["tags"]:
            por_tag[tag].append(linha)
        for v in linha["verificacoes"]:
            if not v["pulada"]:
                por_verificacao[v["tipo"]].append(v)

    tentativas = len(resultados) + len(erros)
    custos = [linha["custo_usd"] for linha in resultados if linha["custo_usd"] is not None]
    latencias = [linha["latencia_modelo_s"] for linha in resultados if linha["latencia_modelo_s"]]
    return {
        "meta": meta,
        "geral": _taxa(resultados),
        "erros": {
            "total": len(erros),
            "taxa": round(len(erros) / tentativas, 4) if tentativas else 0.0,
        },
        "por_tag": {tag: _taxa(linhas) for tag, linhas in sorted(por_tag.items())},
        "por_verificacao": {t: _taxa(vs) for t, vs in sorted(por_verificacao.items())},
        "por_caso": {
            caso: {
                "passaram": sum(1 for linha in linhas if linha["passou"]),
                "total": len(linhas),
            }
            for caso, linhas in sorted(por_caso.items())
        },
        "verificacoes_puladas": sum(
            1 for linha in resultados for v in linha["verificacoes"] if v["pulada"]
        ),
        "tokens": {
            chave: sum(linha["uso"][chave] for linha in resultados)
            for chave in ("entrada", "saida", "cache_leitura", "cache_escrita")
        },
        "custo_usd": round(sum(custos), 4) if custos else None,
        "latencia_modelo_s": (
            {
                "p50": round(statistics.median(latencias), 2),
                "p95": round(_percentil(latencias, 0.95), 2),
            }
            if latencias
            else None
        ),
        "modelos": sorted({linha["modelo"] for linha in resultados if linha["modelo"]}),
    }


def _pct(t: dict[str, Any]) -> str:
    return f"{t['passaram']}/{t['total']} ({t['taxa']:.0%})"


def markdown(
    resumo: dict[str, Any], resultados: list[dict[str, Any]], erros: list[dict[str, Any]]
) -> str:
    g, meta = resumo["geral"], resumo["meta"]
    linhas = [
        f"## Evals: agente `{meta['agente']}`",
        "",
        f"**{_pct(g)} das tentativas passaram** "
        f"(IC 95%: {g['ic95'][0]:.0%} a {g['ic95'][1]:.0%}; "
        f"{meta['casos']} casos x {meta['repeticoes']} repetições)",
        "",
    ]
    if resumo["erros"]["total"]:
        linhas += [
            f"⚠️ {resumo['erros']['total']} tentativas terminaram em erro de infraestrutura "
            "e ficaram fora da taxa acima.",
            "",
        ]
    if resumo["verificacoes_puladas"]:
        linhas += [
            f"ℹ️ {resumo['verificacoes_puladas']} verificações com juiz foram puladas "
            "(juiz desligado).",
            "",
        ]

    linhas += ["| Tag | Aprovação |", "| --- | --- |"]
    linhas += [f"| {tag} | {_pct(t)} |" for tag, t in resumo["por_tag"].items()]
    linhas += ["", "| Tipo de verificação | Aprovação |", "| --- | --- |"]
    linhas += [f"| `{tipo}` | {_pct(t)} |" for tipo, t in resumo["por_verificacao"].items()]

    custo = resumo["custo_usd"]
    lat = resumo["latencia_modelo_s"]
    tokens = resumo["tokens"]
    latencia = f"{lat['p50']}s / {lat['p95']}s" if lat else "n/d"
    linhas += [
        "",
        "| Métrica | Valor |",
        "| --- | --- |",
        f"| Modelo que respondeu | {', '.join(resumo['modelos']) or 'n/d'} |",
        f"| Tokens (entrada / saída) | {tokens['entrada']} / {tokens['saida']} |",
        f"| Custo | {'US$ ' + format(custo, '.4f') if custo is not None else 'n/d'} |",
        f"| Latência do modelo (p50 / p95) | {latencia} |",
    ]

    falhas = [linha for linha in resultados if not linha["passou"]]
    if falhas:
        linhas += ["", "### Falhas", "", "| Caso | Rep | Motivo |", "| --- | --- | --- |"]
        for linha in falhas:
            motivos = [v["motivo"] for v in linha["verificacoes"] if not v["passou"]]
            if linha["status"] != "ok":
                motivos.insert(0, f"status {linha['status']}")
            motivo = "; ".join(m for m in motivos if m).replace("|", "\\|").replace("\n", " ")
            linhas.append(f"| `{linha['caso']}` | {linha['rep']} | {motivo} |")
    if erros:
        linhas += ["", "### Erros de infraestrutura", "", "| Caso | Rep | Etapa | Erro |",
                   "| --- | --- | --- | --- |"]  # fmt: skip
        for e in erros:
            mensagem = e["erro"]["mensagem"].replace("|", "\\|").replace("\n", " ")[:200]
            linhas.append(
                f"| `{e['caso']}` | {e['rep']} | {e['erro']['etapa']} | "
                f"{e['erro']['tipo']}: {mensagem} |"
            )
    return "\n".join(linhas) + "\n"


def comparar(base: dict[str, Any], novo: dict[str, Any]) -> dict[str, Any]:
    """Compara dois relatórios por caso. Regressão: a fração de aprovação do caso caiu."""

    def fracoes(relatorio: dict[str, Any]) -> dict[str, float]:
        return {
            caso: c["passaram"] / c["total"]
            for caso, c in relatorio["resumo"]["por_caso"].items()
            if c["total"]
        }

    antes, depois = fracoes(base), fracoes(novo)
    comuns = sorted(set(antes) & set(depois))
    return {
        "taxa_base": base["resumo"]["geral"]["taxa"],
        "taxa_nova": novo["resumo"]["geral"]["taxa"],
        "delta": round(novo["resumo"]["geral"]["taxa"] - base["resumo"]["geral"]["taxa"], 4),
        "regressoes": [c for c in comuns if depois[c] < antes[c]],
        "melhorias": [c for c in comuns if depois[c] > antes[c]],
        "casos_novos": sorted(set(depois) - set(antes)),
        "casos_removidos": sorted(set(antes) - set(depois)),
    }


def markdown_comparacao(c: dict[str, Any]) -> str:
    def lista(casos: list[str]) -> str:
        return ", ".join(f"`{x}`" for x in casos) or "nenhum"

    return (
        "## Comparação com a referência\n\n"
        f"Taxa de aprovação: {c['taxa_base']:.0%} → {c['taxa_nova']:.0%} "
        f"({c['delta']:+.0%})\n\n"
        f"- Regressões: {lista(c['regressoes'])}\n"
        f"- Melhorias: {lista(c['melhorias'])}\n"
        f"- Casos novos: {lista(c['casos_novos'])}\n"
        f"- Casos removidos: {lista(c['casos_removidos'])}\n"
    )
