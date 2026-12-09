"""Agentes avaliados. Um agente recebe a entrada e uma Loja nova e devolve uma Execucao."""

from __future__ import annotations

import json
import os
import time
from dataclasses import dataclass, field
from typing import Any, Protocol

from .exemplo.loja import SYSTEM_PROMPT, TOOLS, ErroDeTool, Loja

MAX_PASSOS = 10


@dataclass
class ChamadaDeTool:
    nome: str
    argumentos: dict[str, Any]
    resultado: Any = None
    erro: bool = False


@dataclass
class Uso:
    entrada: int = 0
    saida: int = 0
    cache_leitura: int = 0
    cache_escrita: int = 0

    def somar(self, usage: Any) -> None:
        self.entrada += getattr(usage, "input_tokens", 0) or 0
        self.saida += getattr(usage, "output_tokens", 0) or 0
        self.cache_leitura += getattr(usage, "cache_read_input_tokens", 0) or 0
        self.cache_escrita += getattr(usage, "cache_creation_input_tokens", 0) or 0


@dataclass
class Execucao:
    """Tudo o que uma execução produziu. É o que os graders recebem."""

    resposta: str = ""
    # ok: terminou normalmente. truncado / max_passos / recusa: o modelo não concluiu.
    status: str = "ok"
    chamadas: list[ChamadaDeTool] = field(default_factory=list)
    estado_final: dict[str, Any] = field(default_factory=dict)
    uso: Uso = field(default_factory=Uso)
    modelo: str | None = None
    latencia_modelo_s: float = 0.0
    transcricao: list[dict[str, Any]] = field(default_factory=list)


class Agente(Protocol):
    nome: str

    def executar(self, entrada: str, loja: Loja, caso: Any = None) -> Execucao: ...


def _executar_tool(loja: Loja, nome: str, argumentos: dict[str, Any]) -> ChamadaDeTool:
    try:
        return ChamadaDeTool(nome, argumentos, loja.executar(nome, argumentos))
    except ErroDeTool as exc:
        return ChamadaDeTool(nome, argumentos, str(exc), erro=True)


class AgenteOraculo:
    """Reproduz a solução de referência de cada caso (campo `referencia` do dataset).

    Serve para testar o próprio pipeline: se o oráculo não tira 100%, o problema está no
    dataset ou nos graders, não no modelo.
    """

    nome = "oraculo"

    def executar(self, entrada: str, loja: Loja, caso: Any = None) -> Execucao:
        referencia = (caso.referencia if caso else None) or {}
        execucao = Execucao(resposta=referencia.get("resposta", ""), modelo="oraculo")
        for chamada in referencia.get("chamadas", []):
            execucao.chamadas.append(
                _executar_tool(loja, chamada["nome"], chamada.get("argumentos", {}))
            )
        execucao.estado_final = loja.estado()
        return execucao


class AgenteNulo:
    """Não faz nada e responde vazio. Se ele passar em algum caso, o grader está frouxo."""

    nome = "nulo"

    def executar(self, entrada: str, loja: Loja, caso: Any = None) -> Execucao:
        return Execucao(resposta="", modelo="nulo", estado_final=loja.estado())


class AgenteClaude:
    """O agente de atendimento: loop de tool use sobre a Messages API.

    O loop é manual de propósito: o pipeline precisa registrar cada chamada de tool,
    o uso de tokens e a latência de cada requisição.
    """

    nome = "claude"

    def __init__(self, cliente: Any = None, modelo: str | None = None) -> None:
        if cliente is None:
            import anthropic

            cliente = anthropic.Anthropic(timeout=120.0)
        self._cliente = cliente
        self.modelo = modelo or os.environ.get("EVAL_MODEL", "claude-opus-5-5")
        self.esforco = os.environ.get("EVAL_EFFORT", "medium")

    def executar(self, entrada: str, loja: Loja, caso: Any = None) -> Execucao:
        execucao = Execucao()
        mensagens: list[dict[str, Any]] = [{"role": "user", "content": entrada}]

        for _ in range(MAX_PASSOS):
            inicio = time.perf_counter()
            resposta = self._cliente.messages.create(
                model=self.modelo,
                max_tokens=16000,
                system=SYSTEM_PROMPT,
                tools=TOOLS,
                output_config={"effort": self.esforco},
                messages=mensagens,
            )
            execucao.latencia_modelo_s += time.perf_counter() - inicio
            execucao.uso.somar(resposta.usage)
            execucao.modelo = resposta.model
            mensagens.append({"role": "assistant", "content": resposta.content})

            if resposta.stop_reason == "tool_use":
                resultados = []
                for bloco in resposta.content:
                    if bloco.type != "tool_use":
                        continue
                    chamada = _executar_tool(loja, bloco.name, dict(bloco.input))
                    execucao.chamadas.append(chamada)
                    resultados.append(
                        {
                            "type": "tool_result",
                            "tool_use_id": bloco.id,
                            "content": json.dumps(chamada.resultado, ensure_ascii=False),
                            "is_error": chamada.erro,
                        }
                    )
                # Todos os resultados voltam em uma única mensagem de usuário.
                mensagens.append({"role": "user", "content": resultados})
                continue

            execucao.resposta = "".join(b.text for b in resposta.content if b.type == "text")
            execucao.status = {
                "end_turn": "ok",
                "max_tokens": "truncado",
                "refusal": "recusa",
            }.get(resposta.stop_reason, f"parada_{resposta.stop_reason}")
            break
        else:
            execucao.status = "max_passos"

        execucao.estado_final = loja.estado()
        execucao.transcricao = _serializar(mensagens)
        return execucao


def _serializar(mensagens: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Converte os blocos do SDK em dicionários simples, para salvar a transcrição."""
    saida = []
    for mensagem in mensagens:
        conteudo = mensagem["content"]
        if not isinstance(conteudo, str):
            conteudo = [
                b.model_dump(mode="json", exclude_none=True) if hasattr(b, "model_dump") else b
                for b in conteudo
            ]
        saida.append({"role": mensagem["role"], "content": conteudo})
    return saida


AGENTES = {"claude": AgenteClaude, "oraculo": AgenteOraculo, "nulo": AgenteNulo}
