"""Tipos de dados: caso de teste e saída do sistema avaliado."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True)
class Case:
    """Um caso de avaliação. `expected` é livre: cada métrica lê as chaves que entende."""

    id: str
    input: str
    expected: dict[str, Any] = field(default_factory=dict)
    tags: tuple[str, ...] = ()
    split: str = "test"


@dataclass
class Output:
    """O que o sistema avaliado devolve para um caso."""

    answer: str = ""
    contexts: list[str] = field(default_factory=list)  # textos recuperados, na ordem de ranking
    context_ids: list[str] = field(default_factory=list)  # ids estáveis dos trechos (para métricas de recuperação)
    refused: bool = False
    tokens_in: int = 0
    tokens_out: int = 0
    meta: dict[str, Any] = field(default_factory=dict)
