"""Relatórios em Markdown a partir de execuções e comparações."""

from __future__ import annotations

from .compare import Comparison
from .runner import Run


def run_report(run: Run) -> str:
    s = run.summary
    lines = [
        f"# Execução `{run.meta['name']}`",
        "",
        f"Modelo: `{run.meta['model']}` · casos: {run.meta['n_cases']} · split: {run.meta.get('split') or 'todos'}",
        "",
        "| Métrica | Média | IC 95% | n |",
        "|---|---|---|---|",
    ]
    for name, v in s["metrics"].items():
        lines.append(f"| {name} | {v['mean']:.3f} | [{v['ci95'][0]:.3f}, {v['ci95'][1]:.3f}] | {v['n']} |")
    lines += [
        "",
        f"Latência p50 {s['latency_p50_s']:.3f}s, p95 {s['latency_p95_s']:.3f}s · taxa de erro {s['error_rate']:.1%} "
        f"· custo total US$ {s['cost_usd_total']:.4f}",
        "",
    ]
    failing = [r for r in run.rows if r["error"] or any(v == 0.0 for v in r["metrics"].values() if v is not None)]
    worst = sorted(failing, key=lambda r: r["id"])[:10]
    if worst:
        lines += ["## Casos com falha (até 10)", ""]
        lines += [f"- `{r['id']}`: {r['error'] or 'métrica zerada'}" for r in worst]
        lines.append("")
    return "\n".join(lines)


def comparison_report(base: Run, new: Run, cmp: Comparison) -> str:
    lines = [
        f"# `{new.meta['name']}` contra `{base.meta['name']}`",
        "",
        "| Métrica | Base | Novo | Δ | IC 95% de Δ (pareado) | Pares | Veredito |",
        "|---|---|---|---|---|---|---|",
    ]
    for d in cmp.deltas:
        lines.append(f"| {d.metric} | {d.base:.3f} | {d.new:.3f} | {d.delta:+.3f} | [{d.ci95[0]:+.3f}, {d.ci95[1]:+.3f}] | {d.n_paired} | {d.verdict} |")
    lines += ["", f"Latência p95: {cmp.latency_p95_base:.3f}s → {cmp.latency_p95_new:.3f}s", ""]
    lines.append("**Portão: APROVADO**" if cmp.passed else f"**Portão: REPROVADO** ({', '.join(cmp.failed)})")
    return "\n".join(lines) + "\n"
