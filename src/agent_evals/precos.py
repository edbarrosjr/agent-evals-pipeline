"""Custo em dólares a partir dos tokens registrados pela API (nunca estimados)."""

from __future__ import annotations

from typing import Any

# US$ por milhão de tokens: (entrada, saída, leitura de cache). Escrita de cache: 1,25x entrada.
PRECOS: dict[str, tuple[float, float, float]] = {
    "claude-fable-5-2": (8.00, 40.00, 0.20),
    "claude-opus-5-5": (4.00, 20.00, 0.20),
    "claude-sonnet-5-5": (2.00, 10.00, 0.10),
    "claude-haiku-5-5": (0.10, 0.50, 0.01),
}


def custo_usd(modelo: str | None, uso: dict[str, Any]) -> float | None:
    """Devolve None quando o modelo não está na tabela, em vez de supor um preço."""
    if not modelo or modelo not in PRECOS:
        return None
    entrada, saida, leitura = PRECOS[modelo]
    total = (
        uso.get("entrada", 0) * entrada
        + uso.get("saida", 0) * saida
        + uso.get("cache_leitura", 0) * leitura
        + uso.get("cache_escrita", 0) * entrada * 1.25
    )
    return round(total / 1_000_000, 6)
