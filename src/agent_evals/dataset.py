"""Leitura e validação dos casos de avaliação (JSONL, um caso por linha)."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from .graders import GRADERS


@dataclass(frozen=True)
class Caso:
    id: str
    entrada: str
    # Verificações independentes. O caso passa quando todas passam.
    verificacoes: list[dict[str, Any]]
    tags: list[str] = field(default_factory=list)
    # Solução de referência, usada só pelo agente oráculo. O agente avaliado nunca a vê.
    referencia: dict[str, Any] | None = None
    nota: str = ""


def carregar(caminho: str | Path) -> list[Caso]:
    casos: list[Caso] = []
    for n, linha in enumerate(Path(caminho).read_text(encoding="utf-8").splitlines(), start=1):
        if not linha.strip():
            continue
        try:
            caso = Caso(**json.loads(linha))
        except (json.JSONDecodeError, TypeError) as exc:
            raise ValueError(f"{caminho}:{n}: caso inválido ({exc})") from exc
        if not caso.verificacoes:
            raise ValueError(f"{caminho}:{n}: caso {caso.id!r} sem verificações")
        for v in caso.verificacoes:
            if v.get("tipo") not in GRADERS:
                raise ValueError(
                    f"{caminho}:{n}: tipo de verificação desconhecido {v.get('tipo')!r}"
                )
        casos.append(caso)
    ids = [c.id for c in casos]
    duplicados = sorted({i for i in ids if ids.count(i) > 1})
    if duplicados:
        raise ValueError(f"{caminho}: ids duplicados: {', '.join(duplicados)}")
    if not casos:
        raise ValueError(f"{caminho}: dataset vazio")
    return casos
