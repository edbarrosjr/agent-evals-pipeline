"""Cliente falso da API: devolve mensagens roteirizadas com os tipos reais do SDK."""

from __future__ import annotations

from types import SimpleNamespace
from typing import Any

import pytest
from anthropic.types import Message


def mensagem(blocos: list[dict[str, Any]], stop_reason: str = "end_turn") -> Message:
    return Message.model_validate(
        {
            "id": "msg_teste",
            "type": "message",
            "role": "assistant",
            "model": "claude-opus-5-5",
            "content": blocos,
            "stop_reason": stop_reason,
            "stop_sequence": None,
            "usage": {"input_tokens": 100, "output_tokens": 20},
        }
    )


def texto(valor: str, stop_reason: str = "end_turn") -> Message:
    return mensagem([{"type": "text", "text": valor}], stop_reason)


def tool_use(*chamadas: tuple[str, dict[str, Any]]) -> Message:
    blocos = [
        {"type": "tool_use", "id": f"toolu_{i}", "name": nome, "input": args}
        for i, (nome, args) in enumerate(chamadas)
    ]
    return mensagem(blocos, "tool_use")


class ClienteFalso:
    """Imita `anthropic.Anthropic().messages` e guarda as requisições recebidas."""

    def __init__(self, respostas: list[Any], veredito: Any = None) -> None:
        self._respostas = list(respostas)
        self._veredito = veredito
        self.requisicoes: list[dict[str, Any]] = []
        self.messages = SimpleNamespace(create=self._create, parse=self._parse)

    def _create(self, **kwargs: Any) -> Message:
        # Copia a lista: o agente continua acrescentando mensagens depois da chamada.
        self.requisicoes.append({**kwargs, "messages": list(kwargs["messages"])})
        resposta = self._respostas.pop(0)
        if isinstance(resposta, Exception):
            raise resposta
        return resposta

    def _parse(self, **kwargs: Any) -> Any:
        self.requisicoes.append(kwargs)
        if isinstance(self._veredito, Exception):
            raise self._veredito
        return SimpleNamespace(
            parsed_output=kwargs["output_format"](**self._veredito), stop_reason="end_turn"
        )


@pytest.fixture
def cliente_falso():
    return ClienteFalso
