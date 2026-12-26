"""Comparação estatística entre duas execuções e portão de regressão."""

from __future__ import annotations

import math
from dataclasses import dataclass

from .runner import Run
from .stats import paired_bootstrap_diff


@dataclass(frozen=True)
class MetricDelta:
    metric: str
    base: float
    new: float
    delta: float
    ci95: tuple[float, float]
    n_paired: int
    verdict: str  # "melhora" | "regressão" | "sem diferença detectável" | "dados insuficientes"


@dataclass(frozen=True)
class Comparison:
    deltas: list[MetricDelta]
    latency_p95_base: float
    latency_p95_new: float
    failed: list[str]  # métricas (ou critérios) que reprovaram o portão

    @property
    def passed(self) -> bool:
        return not self.failed


def compare_runs(
    base: Run,
    new: Run,
    tolerance: float = 0.02,
    min_pairs: int = 10,
    latency_factor: float | None = None,
) -> Comparison:
    """Compara `new` com `base` casos a casos (pareado por id).

    Regra do portão: uma métrica reprova quando a queda média passa de `tolerance` **e** o IC 95% da diferença
    pareada fica inteiro abaixo de zero (regressão significativa), ou quando a queda passa de 3x a tolerância mesmo
    sem significância. Com poucos pares (< `min_pairs`) não há veredito estatístico: a métrica fica "dados insuficientes"
    e só reprova pela queda grande. `latency_factor` (ex.: 1.5) reprova se o p95 de latência crescer mais que isso.
    """
    deltas: list[MetricDelta] = []
    failed: list[str] = []
    for m in new.meta["metrics"]:
        if m not in base.meta["metrics"]:
            continue
        b, n = base.metric_values(m), new.metric_values(m)
        common = sorted(set(b) & set(n))
        if not common:
            continue
        bv, nv = [b[i] for i in common], [n[i] for i in common]
        mean, lo, hi = paired_bootstrap_diff(nv, bv)
        base_mean, new_mean = sum(bv) / len(bv), sum(nv) / len(nv)
        if len(common) < min_pairs:
            verdict = "dados insuficientes"
        elif hi < 0:
            verdict = "regressão"
        elif lo > 0:
            verdict = "melhora"
        else:
            verdict = "sem diferença detectável"
        drop = -mean
        if (verdict == "regressão" and drop > tolerance) or drop > 3 * tolerance:
            failed.append(m)
        deltas.append(MetricDelta(m, base_mean, new_mean, mean, (lo, hi), len(common), verdict))
    p95_b, p95_n = base.summary["latency_p95_s"], new.summary["latency_p95_s"]
    # piso de 1 ms: uma linha de base instantânea não pode tornar qualquer latência "infinitamente pior" nem imune
    if latency_factor is not None and not math.isnan(p95_b) and p95_n > latency_factor * max(p95_b, 0.001):
        failed.append("latency_p95")
    if new.summary["error_rate"] > base.summary["error_rate"]:
        failed.append("error_rate")
    return Comparison(deltas, p95_b, p95_n, failed)
