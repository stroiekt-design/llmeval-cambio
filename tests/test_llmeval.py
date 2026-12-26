import json
import math

import pytest

from llmeval import Case, Output, compare_runs, run_suite
from llmeval.cli import main
from llmeval.metrics import METRICS, norm
from llmeval.report import comparison_report, run_report
from llmeval.runner import Run, load_cases
from llmeval.stats import bootstrap_ci, paired_bootstrap_diff, percentile, wilson

CASES = [Case(id=f"c{i:02d}", input=f"pergunta {i}", expected={"answer_any": [str(i)], "relevant_ids": [f"d{i}"]}, split="test") for i in range(40)]


def good_system(case: Case) -> Output:
    n = case.id[1:].lstrip("0") or "0"
    return Output(answer=f"A resposta é {n} [1].", contexts=["trecho"], context_ids=[f"d{int(n)}"])


def make_degraded(rate: float):
    """Sistema que erra deterministicamente uma fração `rate` dos casos."""

    def system(case: Case) -> Output:
        n = int(case.id[1:])
        if n < rate * len(CASES):
            return Output(answer="não sei", contexts=["trecho"], context_ids=["outro"])
        return good_system(case)

    return system


def test_wilson_valores_conhecidos():
    p, lo, hi = wilson(8, 10)
    assert p == 0.8 and 0.49 < lo < 0.50 and 0.94 < hi < 0.95
    assert wilson(0, 0)[0] != wilson(0, 0)[0]  # NaN


def test_bootstrap_deterministico_e_contem_a_media():
    vals = [0.0, 1.0] * 20
    a, b = bootstrap_ci(vals, seed=3), bootstrap_ci(vals, seed=3)
    assert a == b and a[1] < a[0] < a[2]


def test_paired_bootstrap_exige_mesmo_tamanho_e_detecta_diferenca():
    with pytest.raises(ValueError):
        paired_bootstrap_diff([1.0], [1.0, 0.0])
    mean, lo, hi = paired_bootstrap_diff([1.0] * 30, [0.0] * 30)
    assert mean == 1.0 and lo == hi == 1.0


def test_percentile():
    assert percentile([1, 2, 3, 4], 0.5) == 2.5 and math.isnan(percentile([], 0.5))


def test_norm_remove_acentos():
    assert norm("  Ação   ÚNICA ") == "acao unica"


def test_metricas_respondem_none_quando_nao_se_aplicam():
    case = Case("x", "q")
    assert METRICS["hit@1"](case, Output()) is None and METRICS["answer_contains"](case, Output()) is None
    assert METRICS["refusal_correct"](case, Output()) is None


def test_refusal_e_answer_contains():
    c = Case("x", "q", expected={"should_refuse": True, "answer_any": ["10"]})
    assert METRICS["refusal_correct"](c, Output(refused=True)) == 1.0
    assert METRICS["answer_contains"](c, Output(answer="são 10", refused=False)) == 1.0
    assert METRICS["answer_contains"](c, Output(answer="são 10", refused=True)) == 0.0


def test_citation_valid_e_grounded():
    c = Case("x", "q", expected={"require_citation": True})
    assert METRICS["citation_valid"](c, Output(answer="vale 5 [1] e [3]", contexts=["a", "b"])) == 0.5
    assert METRICS["citation_valid"](c, Output(answer="sem citação", contexts=["a"])) == 0.0
    assert METRICS["grounded"](c, Output(answer="spread medio cambio", contexts=["o spread medio do cambio sobe"])) == 1.0
    assert METRICS["grounded"](c, Output(answer="xyzzyx qwerty", contexts=["outro texto"])) == 0.0


def test_run_suite_mede_e_agrega():
    run = run_suite(good_system, CASES, ["hit@1", "answer_contains", "citation_valid"], name="ok")
    s = run.summary
    assert s["metrics"]["hit@1"]["mean"] == 1.0 and s["metrics"]["answer_contains"]["n"] == 40
    assert s["error_rate"] == 0.0 and s["latency_p95_s"] >= 0


def test_erro_no_sistema_vira_falha_do_caso():
    def boom(case: Case) -> Output:
        if case.id == "c03":
            raise RuntimeError("quebrou")
        return good_system(case)

    run = run_suite(boom, CASES, ["answer_contains"])
    bad = next(r for r in run.rows if r["id"] == "c03")
    assert "RuntimeError" in bad["error"] and bad["metrics"]["answer_contains"] is None
    assert run.summary["error_rate"] == 1 / 40


def test_metrica_desconhecida_e_split_vazio():
    with pytest.raises(ValueError, match="desconhecidas"):
        run_suite(good_system, CASES, ["nao_existe"])
    with pytest.raises(ValueError, match="nenhum caso"):
        run_suite(good_system, CASES, ["hit@1"], split="dev")


def test_custo_usa_a_tabela_de_precos(monkeypatch):
    from llmeval import runner

    monkeypatch.setitem(runner.PRICES, "modelo-x", (3.0, 15.0))
    run = run_suite(lambda c: Output(answer="1", tokens_in=1_000_000, tokens_out=100_000), CASES[:2], ["answer_contains"], model="modelo-x")
    assert run.rows[0]["cost_usd"] == 4.5 and run.summary["cost_usd_total"] == 9.0


def test_save_load_ida_e_volta(tmp_path):
    run = run_suite(good_system, CASES, ["hit@1"], name="rt")
    run.save(tmp_path / "r.json")
    again = Run.load(tmp_path / "r.json")
    assert again.rows == run.rows and again.summary["metrics"]["hit@1"]["mean"] == 1.0


def test_load_cases_rejeita_ids_repetidos(tmp_path):
    f = tmp_path / "s.json"
    f.write_text(json.dumps([{"id": "a", "input": "x"}, {"id": "a", "input": "y"}]))
    with pytest.raises(ValueError, match="repetidos"):
        load_cases(f)


def test_portao_reprova_regressao_significativa():
    base = run_suite(make_degraded(0.0), CASES, ["answer_contains", "hit@1"], name="base")
    worse = run_suite(make_degraded(0.4), CASES, ["answer_contains", "hit@1"], name="pior")
    cmp = compare_runs(base, worse, tolerance=0.02)
    assert not cmp.passed and set(cmp.failed) >= {"answer_contains", "hit@1"}
    assert {d.verdict for d in cmp.deltas} == {"regressão"}
    assert "REPROVADO" in comparison_report(base, worse, cmp)


def test_portao_aprova_igual_e_melhora():
    base = run_suite(make_degraded(0.4), CASES, ["answer_contains"], name="base")
    same = compare_runs(base, run_suite(make_degraded(0.4), CASES, ["answer_contains"]))
    better = compare_runs(base, run_suite(make_degraded(0.0), CASES, ["answer_contains"]))
    assert same.passed and same.deltas[0].verdict == "sem diferença detectável"
    assert better.passed and better.deltas[0].verdict == "melhora"


def test_poucos_pares_nao_da_veredito_estatistico_mas_reprova_queda_grande():
    few = CASES[:6]
    base = run_suite(make_degraded(0.0), few, ["answer_contains"])
    worse = run_suite(lambda c: Output(answer="não sei"), few, ["answer_contains"])
    cmp = compare_runs(base, worse, tolerance=0.02, min_pairs=10)
    assert cmp.deltas[0].verdict == "dados insuficientes" and cmp.failed == ["answer_contains"]


def test_portao_de_latencia_e_de_erros():
    import time

    def slow(case: Case) -> Output:
        time.sleep(0.02)
        return good_system(case)

    base = run_suite(good_system, CASES[:12], ["answer_contains"])
    cmp = compare_runs(base, run_suite(slow, CASES[:12], ["answer_contains"]), latency_factor=1.5)
    assert "latency_p95" in cmp.failed


def test_cli_codigos_de_saida(tmp_path):
    base, bad = tmp_path / "base.json", tmp_path / "bad.json"
    run_suite(make_degraded(0.0), CASES, ["answer_contains"], name="base").save(base)
    run_suite(make_degraded(0.5), CASES, ["answer_contains"], name="bad").save(bad)
    assert main(["compare", str(base), str(base)]) == 0
    assert main(["compare", str(base), str(bad), "--report", str(tmp_path / "r.md")]) == 1
    assert "REPROVADO" in (tmp_path / "r.md").read_text(encoding="utf-8")


def test_relatorio_lista_casos_com_falha():
    run = run_suite(make_degraded(0.2), CASES, ["answer_contains"], name="r")
    text = run_report(run)
    assert "Casos com falha" in text and "`c00`" in text


def test_portao_reprova_aumento_da_taxa_de_erro():
    def flaky(case: Case) -> Output:
        if case.id == "c01":
            raise ValueError("falha")
        return good_system(case)

    base = run_suite(good_system, CASES, ["answer_contains"])
    cmp = compare_runs(base, run_suite(flaky, CASES, ["answer_contains"]))
    assert "error_rate" in cmp.failed
