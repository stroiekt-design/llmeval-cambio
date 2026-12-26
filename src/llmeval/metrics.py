"""Métricas por caso. Cada métrica devolve um float em [0, 1] ou None quando não se aplica ao caso.

Uma métrica é `f(case, output) -> float | None`. Use `METRICS` (nome -> função) ou registre a sua com `register`.
"""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Callable

from .types import Case, Output

Metric = Callable[[Case, Output], "float | None"]
METRICS: dict[str, Metric] = {}


def register(name: str) -> Callable[[Metric], Metric]:
    def deco(fn: Metric) -> Metric:
        METRICS[name] = fn
        return fn

    return deco


def norm(text: str) -> str:
    """Minúsculas, sem acentos e com espaços colapsados."""
    decomposed = unicodedata.normalize("NFKD", text.lower())
    return " ".join("".join(c for c in decomposed if not unicodedata.combining(c)).split())


def _hit_at(k: int) -> Metric:
    def metric(case: Case, out: Output) -> float | None:
        rel = case.expected.get("relevant_ids")
        if rel is None:
            return None
        return float(any(i in set(rel) for i in out.context_ids[:k]))

    return metric


for _k in (1, 3, 5):
    METRICS[f"hit@{_k}"] = _hit_at(_k)


@register("mrr")
def mrr(case: Case, out: Output) -> float | None:
    rel = case.expected.get("relevant_ids")
    if rel is None:
        return None
    for rank, cid in enumerate(out.context_ids[:10], start=1):
        if cid in set(rel):
            return 1.0 / rank
    return 0.0


@register("answer_contains")
def answer_contains(case: Case, out: Output) -> float | None:
    """1 se a resposta (não recusada) contém qualquer uma das alternativas de `expected["answer_any"]`."""
    options = case.expected.get("answer_any")
    if not options:
        return None
    if out.refused:
        return 0.0
    text = norm(out.answer)
    return float(any(norm(str(o)) in text for o in options))


@register("citation_valid")
def citation_valid(case: Case, out: Output) -> float | None:
    """Fração das citações `[n]` que apontam para um trecho existente; None se não houve resposta ou citação."""
    if out.refused or not out.answer:
        return None
    cited = [int(n) for n in re.findall(r"\[(\d+)\]", out.answer)]
    if not cited:
        return 0.0 if case.expected.get("require_citation") else None
    return sum(1 <= n <= len(out.contexts) for n in cited) / len(cited)


@register("grounded")
def grounded(case: Case, out: Output) -> float | None:
    """Ancoragem lexical: fração das palavras de conteúdo da resposta que aparecem nos trechos. Proxy barato, não substitui juiz."""
    if out.refused or not out.answer or not out.contexts:
        return None
    words = {w for w in re.findall(r"[a-z0-9]{4,}", norm(re.sub(r"\[\d+\]", " ", out.answer)))}
    if not words:
        return None
    pool = set(re.findall(r"[a-z0-9]{4,}", norm(" ".join(out.contexts))))
    return len(words & pool) / len(words)


@register("refusal_correct")
def refusal_correct(case: Case, out: Output) -> float | None:
    """1 se recusou quando devia (`expected["should_refuse"]` verdadeiro) ou respondeu quando devia."""
    should = case.expected.get("should_refuse")
    if should is None:
        return None
    return float(out.refused == bool(should))
