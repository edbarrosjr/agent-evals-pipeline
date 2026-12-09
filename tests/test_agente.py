from agent_evals.agentes import MAX_PASSOS, AgenteClaude
from agent_evals.exemplo.loja import TOOLS, Loja

from .conftest import ClienteFalso, texto, tool_use


def test_loop_de_tools_registra_trajetoria_e_uso():
    cliente = ClienteFalso(
        [
            tool_use(("consultar_pedido", {"pedido_id": "1003"})),
            tool_use(("cancelar_pedido", {"pedido_id": "1003"})),
            texto("Pedido 1003 cancelado."),
        ]
    )
    execucao = AgenteClaude(cliente).executar("Cancela o 1003", Loja())

    assert execucao.status == "ok"
    assert execucao.resposta == "Pedido 1003 cancelado."
    assert [c.nome for c in execucao.chamadas] == ["consultar_pedido", "cancelar_pedido"]
    assert execucao.estado_final == {"cancelados": ["1003"], "chamados": []}
    assert execucao.uso.entrada == 300 and execucao.uso.saida == 60
    assert execucao.modelo == "claude-opus-5-5"
    # user, assistant, tool_result, assistant, tool_result, assistant
    assert [m["role"] for m in execucao.transcricao] == ["user", "assistant"] * 3


def test_requisicao_segue_o_contrato_da_api():
    cliente = ClienteFalso([texto("oi")])
    AgenteClaude(cliente).executar("oi", Loja())
    req = cliente.requisicoes[0]
    assert req["model"] == "claude-opus-5-5"
    assert req["tools"] is TOOLS
    assert req["output_config"] == {"effort": "medium"}
    # Parâmetros que o modelo rejeita não podem aparecer.
    assert not {"temperature", "thinking", "tool_choice"} & set(req)
    for tool in TOOLS:
        assert tool["strict"] is True
        assert tool["input_schema"]["additionalProperties"] is False


def test_chamadas_paralelas_voltam_em_uma_unica_mensagem():
    cliente = ClienteFalso(
        [
            tool_use(
                ("consultar_pedido", {"pedido_id": "1002"}),
                ("calcular_frete", {"cep": "30130010", "peso_kg": 2}),
            ),
            texto("Pronto."),
        ]
    )
    AgenteClaude(cliente).executar("duas coisas", Loja())
    resultados = cliente.requisicoes[1]["messages"][-1]
    assert resultados["role"] == "user"
    assert [r["tool_use_id"] for r in resultados["content"]] == ["toolu_0", "toolu_1"]


def test_erro_de_tool_volta_para_o_modelo_como_is_error():
    cliente = ClienteFalso(
        [tool_use(("consultar_pedido", {"pedido_id": "9999"})), texto("Não encontrei.")]
    )
    execucao = AgenteClaude(cliente).executar("pedido 9999?", Loja())
    resultado = cliente.requisicoes[1]["messages"][-1]["content"][0]
    assert resultado["is_error"] is True
    assert "não encontrado" in resultado["content"]
    assert execucao.chamadas[0].erro is True
    assert execucao.status == "ok"


def test_status_quando_o_modelo_nao_conclui():
    truncado = AgenteClaude(ClienteFalso([texto("resposta cortad", "max_tokens")]))
    assert truncado.executar("x", Loja()).status == "truncado"

    recusa = AgenteClaude(ClienteFalso([texto("", "refusal")]))
    assert recusa.executar("x", Loja()).status == "recusa"

    em_loop = [tool_use(("consultar_pedido", {"pedido_id": "1001"}))] * MAX_PASSOS
    assert AgenteClaude(ClienteFalso(em_loop)).executar("x", Loja()).status == "max_passos"
