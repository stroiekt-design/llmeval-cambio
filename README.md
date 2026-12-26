# llmeval-cambio — avaliação e portão de regressão para sistemas com LLM

Biblioteca pequena e sem dependências para responder, antes de publicar uma mudança em um sistema com LLM (RAG, agente, classificador): **ela melhorou de verdade, ou foi ruído? E o que custou em latência, erro e dinheiro?**

## ⚡ Em 30 segundos

- **Problema:** mudar prompt, modelo ou recuperador e olhar "umas perguntas" não detecta regressão. Médias de duas execuções sem intervalo de confiança escondem ganhos reais e aprovam ruído.
- **O que faz:** roda uma suíte de casos contra qualquer função `Case -> Output`, calcula métricas com intervalo de confiança (Wilson e bootstrap), compara duas execuções **par a par** e devolve um veredito de portão (`exit 1` reprova), considerando qualidade, latência p95, taxa de erro e custo.
- **Caso real incluído:** compara o perfil antigo do [rag-cambio](https://github.com/stroiekt-design/rag-cambio) (BM25 + LSA) com o novo (e5 + cross-encoder) em 63 perguntas held-out sobre normas públicas do Banco Central. Resultado: Hit@1 de 0,32 para 0,70 (diferença +0,38, IC95% pareado [+0,26, +0,53]) e MRR de 0,37 para 0,82; o portão de qualidade **aprova** e o de latência **reprova** (p95 de 3 ms para 4,4 s).
- **Limites:** 63 casos; as métricas de resposta são lexicais (ancoragem, citação, contém-resposta), não um juiz de fidelidade; custo usa a tabela de preços que você informa. Veja `docs/DECISOES.md`.
- **Sem chave de API, sem dependências:** só a biblioteca padrão do Python.

## Uso

```bash
pip install -e ".[dev]"
llmeval run suite.json --system meu_modulo:fabrica --metrics hit@1,mrr,refusal_correct --out runs/novo.json
llmeval compare runs/base.json runs/novo.json --tolerance 0.02 --latency-factor 3 --report comparacao.md   # exit 1 se reprovar
llmeval report runs/novo.json
```

`--system modulo:fabrica` aponta para uma função que devolve `callable(Case) -> Output`. Métricas próprias entram com `llmeval.metrics.register`.

Métricas: `hit@1/3/5`, `mrr` (recuperação); `answer_contains`, `citation_valid`, `grounded` (resposta); `refusal_correct` (recusa fora do escopo).

## Como o portão decide

Uma métrica reprova se a queda média passa da tolerância **e** o IC95% pareado da diferença fica inteiro abaixo de zero, ou se a queda passa de 3x a tolerância. Também reprova: p95 de latência acima de `--latency-factor` vezes o da base, e aumento da taxa de erro. Com menos de `--min-pairs` pares não há veredito estatístico. Motivos de cada regra em [`docs/DECISOES.md`](docs/DECISOES.md).

## Exemplo reproduzível

```bash
export RAG_CAMBIO_DIR=/caminho/para/rag-cambio   # com docs_bcb gerado por scripts/build_corpus.py
python examples/make_suite.py $RAG_CAMBIO_DIR examples/suite_rag_cambio.json
llmeval run examples/suite_rag_cambio.json --system examples.rag_cambio_adapter:baseline  --metrics hit@1,hit@5,mrr,refusal_correct --out examples/runs/baseline.json
llmeval run examples/suite_rag_cambio.json --system examples.rag_cambio_adapter:candidate --metrics hit@1,hit@5,mrr,refusal_correct --out examples/runs/candidate.json
llmeval compare examples/runs/baseline.json examples/runs/candidate.json
```

As execuções do exemplo estão versionadas em [`examples/runs/`](examples/runs/) (só id, erro e métricas por caso, para ficarem pequenas; a suíte é regenerada por `make_suite.py`) com os dois relatórios de comparação; o CI valida que a melhoria passa, que a regressão (comparação invertida) reprova e que o candidato lento é barrado pelo portão de latência.

Os números do exemplo diferem um pouco dos do rag-cambio (0,70 contra 0,68 de Hit@1) porque aqui os casos passam pelo harness (recuperador com k = 10), e não pelo script de avaliação do repositório de origem. Não investiguei a causa exata dos 0,02 de diferença.

## Desenvolvimento

```bash
pip install -e ".[dev]" && ruff check . && mypy src && pytest -q   # 21 testes
```
