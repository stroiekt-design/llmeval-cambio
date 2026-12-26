# `candidate-e5-rerank` contra `baseline-bm25-lsa`

| Métrica | Base | Novo | Δ | IC 95% de Δ (pareado) | Pares | Veredito |
|---|---|---|---|---|---|---|
| hit@1 | 0.319 | 0.702 | +0.383 | [+0.255, +0.532] | 47 | melhora |
| hit@5 | 0.468 | 0.936 | +0.468 | [+0.319, +0.596] | 47 | melhora |
| mrr | 0.370 | 0.816 | +0.446 | [+0.329, +0.568] | 47 | melhora |
| refusal_correct | 0.698 | 0.952 | +0.254 | [+0.127, +0.381] | 63 | melhora |

Latência p95: 0.003s → 4.389s

**Portão: REPROVADO** (latency_p95)
