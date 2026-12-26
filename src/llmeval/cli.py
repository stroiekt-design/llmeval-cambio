"""Linha de comando: `llmeval run`, `llmeval compare`, `llmeval report`."""

from __future__ import annotations

import argparse
import importlib
import sys
from pathlib import Path

from .compare import compare_runs
from .report import comparison_report, run_report
from .runner import Run, load_cases, run_suite


def _load_system(spec: str):
    """`modulo:fabrica` -> chama a fábrica (sem argumentos) e usa o resultado como sistema."""
    module, _, attr = spec.partition(":")
    if not attr:
        raise SystemExit("--system deve ter a forma modulo:fabrica")
    sys.path.insert(0, str(Path.cwd()))
    return getattr(importlib.import_module(module), attr)()


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="llmeval")
    sub = p.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run", help="executa uma suíte contra um sistema")
    r.add_argument("suite")
    r.add_argument("--system", required=True, help="modulo:fabrica que devolve um callable(Case) -> Output")
    r.add_argument("--metrics", required=True, help="métricas separadas por vírgula")
    r.add_argument("--name", default="run")
    r.add_argument("--model", default="local")
    r.add_argument("--split")
    r.add_argument("--out", required=True)
    c = sub.add_parser("compare", help="compara duas execuções e aplica o portão de regressão")
    c.add_argument("base")
    c.add_argument("new")
    c.add_argument("--tolerance", type=float, default=0.02)
    c.add_argument("--min-pairs", type=int, default=10)
    c.add_argument("--latency-factor", type=float)
    c.add_argument("--report")
    rep = sub.add_parser("report", help="relatório em Markdown de uma execução")
    rep.add_argument("run")
    a = p.parse_args(argv)

    if a.cmd == "run":
        run = run_suite(_load_system(a.system), load_cases(a.suite), a.metrics.split(","), name=a.name, model=a.model, split=a.split)
        run.save(a.out)
        print(run_report(run))
        return 0
    if a.cmd == "report":
        print(run_report(Run.load(a.run)))
        return 0
    base, new = Run.load(a.base), Run.load(a.new)
    cmp = compare_runs(base, new, tolerance=a.tolerance, min_pairs=a.min_pairs, latency_factor=a.latency_factor)
    text = comparison_report(base, new, cmp)
    if a.report:
        Path(a.report).write_text(text, encoding="utf-8")
    print(text)
    return 0 if cmp.passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
