"""Estatística para amostras pequenas: IC de proporção (Wilson), bootstrap e bootstrap pareado."""

from __future__ import annotations

import math
import random
from collections.abc import Sequence


def wilson(successes: int, n: int, z: float = 1.96) -> tuple[float, float, float]:
    """Intervalo de Wilson para uma proporção. Devolve (proporção, inferior, superior)."""
    if n == 0:
        return (math.nan, math.nan, math.nan)
    p = successes / n
    denom = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / denom
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / denom
    return (p, max(0.0, centre - half), min(1.0, centre + half))


def _percentile(sorted_values: list[float], q: float) -> float:
    idx = q * (len(sorted_values) - 1)
    lo, hi = math.floor(idx), math.ceil(idx)
    return sorted_values[lo] + (sorted_values[hi] - sorted_values[lo]) * (idx - lo)


def bootstrap_ci(values: Sequence[float], n_boot: int = 2000, alpha: float = 0.05, seed: int = 0) -> tuple[float, float, float]:
    """Média e IC percentil por bootstrap. Determinístico para a mesma semente."""
    vals = list(values)
    if not vals:
        return (math.nan, math.nan, math.nan)
    rng = random.Random(seed)
    n = len(vals)
    means = sorted(sum(vals[rng.randrange(n)] for _ in range(n)) / n for _ in range(n_boot))
    return (sum(vals) / n, _percentile(means, alpha / 2), _percentile(means, 1 - alpha / 2))


def paired_bootstrap_diff(new: Sequence[float], base: Sequence[float], n_boot: int = 5000, alpha: float = 0.05, seed: int = 0) -> tuple[float, float, float]:
    """Diferença média (new − base) por caso, com IC por bootstrap pareado. As listas devem estar alinhadas."""
    if len(new) != len(base):
        raise ValueError(f"amostras de tamanhos diferentes: {len(new)} != {len(base)}")
    diffs = [a - b for a, b in zip(new, base, strict=True)]
    return bootstrap_ci(diffs, n_boot=n_boot, alpha=alpha, seed=seed)


def percentile(values: Sequence[float], q: float) -> float:
    """Percentil `q` (0 a 1) com interpolação linear; NaN se vazio."""
    return _percentile(sorted(values), q) if values else math.nan
