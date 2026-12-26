"""Adaptadores do rag-cambio para o llmeval. Requer o rag-cambio instalado e `RAG_CAMBIO_DIR` apontando para o repositório.

  llmeval run examples/suite_rag_cambio.json --system examples.rag_cambio_adapter:baseline  --metrics hit@1,hit@5,mrr,refusal_correct --out ...
  llmeval run examples/suite_rag_cambio.json --system examples.rag_cambio_adapter:candidate --metrics hit@1,hit@5,mrr,refusal_correct --out ...
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

from llmeval import Case, Output

ROOT = Path(os.environ.get("RAG_CAMBIO_DIR", "../rag-cambio")).resolve()
sys.path.insert(0, str(ROOT / "src"))


def _as_system(pipeline):
    def system(case: Case) -> Output:
        hits = pipeline.retrieve(case.input)
        return Output(
            answer="",
            contexts=[h.chunk.text for h in hits],
            context_ids=[str(h.chunk.id) for h in hits],
            refused=not hits,
        )

    return system


def baseline():
    """Perfil anterior do rag-cambio: híbrido BM25 + LSA com filtro lexical (sem modelos neurais)."""
    from rag_cambio.pipeline import RagPipeline

    return _as_system(RagPipeline(ROOT / "docs_bcb", k=10))


def candidate():
    """Perfil medido em documentos reais: e5-large com título + cross-encoder (também filtra)."""
    from rag_cambio.rerank import corpus_real_pipeline

    return _as_system(corpus_real_pipeline(ROOT / "docs_bcb", k=10))
