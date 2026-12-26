"""Executa uma suíte contra um sistema e produz uma `Run` serializável."""

from __future__ import annotations

import json
import platform
import time
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from .metrics import METRICS
from .stats import bootstrap_ci, percentile
from .types import Case, Output

System = Callable[[Case], Output]

# Preço por milhão de tokens (entrada, saída) em USD. Ajuste para o modelo que você usa; 0 para modelos locais.
PRICES: dict[str, tuple[float, float]] = {"local": (0.0, 0.0)}


@dataclass
class Run:
    """Resultado de uma execução: metadados, linhas por caso e resumo agregado."""

    meta: dict[str, Any]
    rows: list[dict[str, Any]]
    summary: dict[str, Any] = field(default_factory=dict)

    def metric_values(self, name: str) -> dict[str, float]:
        """`{case_id: valor}` só dos casos em que a métrica se aplica."""
        return {r["id"]: r["metrics"][name] for r in self.rows if r["metrics"].get(name) is not None}

    def to_json(self) -> str:
        return json.dumps({"meta": self.meta, "summary": self.summary, "rows": self.rows}, ensure_ascii=False, indent=1)

    def save(self, path: str | Path) -> None:
        Path(path).write_text(self.to_json() + "\n", encoding="utf-8")

    @classmethod
    def load(cls, path: str | Path) -> Run:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        return cls(meta=data["meta"], rows=data["rows"], summary=data.get("summary", {}))


def load_cases(path: str | Path) -> list[Case]:
    """Lê uma suíte em JSON: lista de objetos com `id`, `input`, `expected`, `tags` e `split`."""
    items = json.loads(Path(path).read_text(encoding="utf-8"))
    ids = [i["id"] for i in items]
    if len(ids) != len(set(ids)):
        raise ValueError("a suíte tem ids de caso repetidos")
    return [Case(id=i["id"], input=i["input"], expected=i.get("expected", {}), tags=tuple(i.get("tags", ())), split=i.get("split", "test")) for i in items]


def run_suite(
    system: System,
    cases: Sequence[Case],
    metrics: Sequence[str],
    name: str = "run",
    model: str = "local",
    split: str | None = None,
) -> Run:
    """Roda `system` em cada caso (em ordem), mede latência e métricas. Um erro no sistema vira falha do caso, não aborta a suíte."""
    unknown = [m for m in metrics if m not in METRICS]
    if unknown:
        raise ValueError(f"métricas desconhecidas: {unknown}. Disponíveis: {sorted(METRICS)}")
    selected = [c for c in cases if split is None or c.split == split]
    if not selected:
        raise ValueError("nenhum caso selecionado (confira o split)")
    price_in, price_out = PRICES.get(model, PRICES["local"])
    rows: list[dict[str, Any]] = []
    for case in selected:
        start = time.perf_counter()
        error = None
        try:
            out = system(case)
        except Exception as exc:  # noqa: BLE001 - o harness precisa sobreviver a falhas do sistema avaliado
            out, error = Output(refused=False), f"{type(exc).__name__}: {exc}"
        latency = time.perf_counter() - start
        values = {m: (None if error else METRICS[m](case, out)) for m in metrics}
        rows.append(
            {
                "id": case.id,
                "tags": list(case.tags),
                "split": case.split,
                "latency_s": round(latency, 4),
                "error": error,
                "answer": out.answer,
                "refused": out.refused,
                "context_ids": out.context_ids[:10],
                "tokens_in": out.tokens_in,
                "tokens_out": out.tokens_out,
                "cost_usd": round((out.tokens_in * price_in + out.tokens_out * price_out) / 1e6, 6),
                "metrics": values,
            }
        )
    run = Run(
        meta={"name": name, "model": model, "python": platform.python_version(), "n_cases": len(rows), "split": split, "metrics": list(metrics)}, rows=rows
    )
    run.summary = summarize(run)
    return run


def summarize(run: Run) -> dict[str, Any]:
    """Média e IC 95% por métrica, taxa de erro, latência (p50/p95) e custo."""
    out: dict[str, Any] = {"metrics": {}}
    for m in run.meta["metrics"]:
        vals = list(run.metric_values(m).values())
        mean, lo, hi = bootstrap_ci(vals)
        out["metrics"][m] = {"mean": mean, "ci95": [lo, hi], "n": len(vals)}
    lat = [r["latency_s"] for r in run.rows]
    out["error_rate"] = sum(r["error"] is not None for r in run.rows) / len(run.rows)
    out["latency_p50_s"], out["latency_p95_s"] = percentile(lat, 0.5), percentile(lat, 0.95)
    out["cost_usd_total"] = round(sum(r["cost_usd"] for r in run.rows), 6)
    return out
