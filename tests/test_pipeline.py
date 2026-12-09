import json
from pathlib import Path

import pytest

from agent_evals import relatorio
from agent_evals.agentes import AgenteClaude, AgenteNulo, AgenteOraculo
from agent_evals.cli import main
from agent_evals.dataset import Caso, carregar
from agent_evals.graders import Juiz
from agent_evals.precos import custo_usd
from agent_evals.runner import executar

from .conftest import ClienteFalso, texto, tool_use

DATASET = Path(__file__).parent.parent / "evals/datasets/atendimento.jsonl"


def test_oraculo_passa_em_tudo_e_nulo_em_nada():
    """Sanidade do dataset e dos graders: referência = 100%, não fazer nada = 0%."""
    casos = carregar(DATASET)
    bons, erros = executar(AgenteOraculo(), casos)
    assert not erros
    assert [r["caso"] for r in bons if not r["passou"]] == []

    ruins, erros = executar(AgenteNulo(), casos)
    assert not erros
    assert [r["caso"] for r in ruins if r["passou"]] == []


def test_ambiente_isolado_entre_tentativas():
    caso = Caso(
        id="cancela",
        entrada="x",
        verificacoes=[{"tipo": "estado_final", "chave": "cancelados", "igual": ["1003"]}],
        referencia={"chamadas": [{"nome": "cancelar_pedido", "argumentos": {"pedido_id": "1003"}}]},
    )
    # Se o estado vazasse, a 2ª tentativa falharia: o pedido já estaria cancelado.
    resultados, _ = executar(AgenteOraculo(), [caso], repeticoes=3, paralelismo=1)
    assert [r["passou"] for r in resultados] == [True, True, True]


def test_erro_de_infra_nao_vira_nota_zero():
    caso = Caso(id="c", entrada="x", verificacoes=[{"tipo": "contem", "valor": "x"}])
    agente = AgenteClaude(ClienteFalso([TimeoutError("sem resposta")]))
    resultados, erros = executar(agente, [caso])
    assert resultados == []
    assert erros[0]["erro"]["etapa"] == "agente"
    assert erros[0]["erro"]["tipo"] == "TimeoutError"


def test_erro_do_juiz_e_erro_de_grader():
    caso = Caso(id="c", entrada="x", verificacoes=[{"tipo": "juiz", "criterio": "y"}])
    juiz = Juiz(ClienteFalso([], veredito=RuntimeError("API fora")))
    resultados, erros = executar(AgenteNulo(), [caso], juiz=juiz)
    assert resultados == []
    assert erros[0]["erro"]["etapa"] == "grader"


def test_execucao_incompleta_reprova_mesmo_com_verificacoes_ok():
    caso = Caso(id="c", entrada="x", verificacoes=[{"tipo": "contem", "valor": "pedido"}])
    agente = AgenteClaude(ClienteFalso([texto("Seu pedido est", "max_tokens")]))
    resultados, _ = executar(agente, [caso])
    assert resultados[0]["status"] == "truncado"
    assert resultados[0]["passou"] is False


def test_resumo_custo_e_markdown():
    caso = Caso(
        id="c",
        entrada="x",
        tags=["consulta"],
        verificacoes=[{"tipo": "contem", "valor": "transporte"}],
    )
    agente = AgenteClaude(
        ClienteFalso(
            [tool_use(("consultar_pedido", {"pedido_id": "1002"})), texto("Em transporte.")]
        )
    )
    resultados, erros = executar(agente, [caso])
    meta = {"agente": "claude", "casos": 1, "repeticoes": 1}
    resumo = relatorio.resumir(resultados, erros, meta)

    assert resumo["geral"]["taxa"] == 1.0
    assert resumo["tokens"] == {"entrada": 200, "saida": 40, "cache_leitura": 0,
                                "cache_escrita": 0}  # fmt: skip
    # 200 tokens de entrada a US$ 4/M + 40 de saída a US$ 20/M.
    assert resultados[0]["custo_usd"] == pytest.approx(0.0016)
    assert custo_usd("modelo-desconhecido", {"entrada": 1}) is None
    md = relatorio.markdown(resumo, resultados, erros)
    assert "1/1 (100%)" in md and "claude-opus-5-5" in md


def test_wilson():
    assert relatorio.wilson(0, 0) == (0.0, 0.0)
    baixo, alto = relatorio.wilson(12, 12)
    assert 0.75 < baixo < 0.77 and alto == 1.0
    baixo, alto = relatorio.wilson(50, 100)
    assert 0.40 < baixo < 0.41 and 0.59 < alto < 0.60


def test_comparar_aponta_regressoes():
    def rel(por_caso: dict, taxa: float) -> dict:
        return {"resumo": {"geral": {"taxa": taxa}, "por_caso": por_caso}}

    base = rel({"a": {"passaram": 2, "total": 2}, "b": {"passaram": 0, "total": 2}}, 0.5)
    novo = rel(
        {"a": {"passaram": 1, "total": 2}, "b": {"passaram": 2, "total": 2},
         "c": {"passaram": 1, "total": 1}}, 0.8,
    )  # fmt: skip
    c = relatorio.comparar(base, novo)
    assert c["regressoes"] == ["a"] and c["melhorias"] == ["b"] and c["casos_novos"] == ["c"]
    assert "`a`" in relatorio.markdown_comparacao(c)


def test_dataset_invalido(tmp_path):
    def gravar(*linhas: dict) -> Path:
        p = tmp_path / "d.jsonl"
        p.write_text("\n".join(json.dumps(x) for x in linhas), encoding="utf-8")
        return p

    ok = {"id": "a", "entrada": "x", "verificacoes": [{"tipo": "contem", "valor": "x"}]}
    with pytest.raises(ValueError, match="duplicados"):
        carregar(gravar(ok, ok))
    with pytest.raises(ValueError, match="desconhecido"):
        carregar(gravar({**ok, "verificacoes": [{"tipo": "nao_existe"}]}))
    with pytest.raises(ValueError, match="sem verificações"):
        carregar(gravar({**ok, "verificacoes": []}))


def test_cli_gates(tmp_path, capsys):
    saida = str(tmp_path / "r")
    base = ["rodar", "--dataset", str(DATASET), "--saida", saida]
    assert main([*base, "--agente", "oraculo", "--minimo", "1"]) == 0
    relatorio_json = json.loads((tmp_path / "r/relatorio.json").read_text(encoding="utf-8"))
    assert relatorio_json["resumo"]["geral"]["taxa"] == 1.0
    assert (tmp_path / "r/transcricoes.jsonl").exists()

    assert main([*base, "--agente", "nulo", "--minimo", "0.8"]) == 1
    assert main([*base, "--agente", "nulo", "--maximo", "0"]) == 0
    assert main([*base, "--agente", "oraculo", "--maximo", "0"]) == 1
    assert "abaixo do mínimo" in capsys.readouterr().out

    arquivo = str(tmp_path / "r/relatorio.json")
    assert main(["comparar", arquivo, arquivo]) == 0
