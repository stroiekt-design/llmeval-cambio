"""Converte as perguntas de `rag-cambio/eval/real/questions.json` em uma suíte llmeval.

Uso: python examples/make_suite.py /caminho/rag-cambio examples/suite_rag_cambio.json
Os ids relevantes são os índices dos trechos (de `build_chunks`) que contêm a evidência literal da pergunta.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

root = Path(sys.argv[1]).resolve()
sys.path.insert(0, str(root / "src"))
from rag_cambio.ingest import build_chunks  # noqa: E402

chunks = build_chunks(root / "docs_bcb")
norm = [" ".join(c.text.lower().split()) for c in chunks]
suite = []
for q in json.loads((root / "eval" / "real" / "questions.json").read_text(encoding="utf-8")):
    if q["split"] == "dev":
        continue  # a suíte de exemplo usa só perguntas held-out (test e test2)
    expected: dict = {}
    if q["type"] == "in_scope":
        ev = " ".join(q["evidence"].lower().split())
        expected = {"relevant_ids": [str(i) for i, t in enumerate(norm) if ev in t], "should_refuse": False}
    else:
        expected = {"should_refuse": True}
    suite.append({"id": q["id"], "input": q["question"], "expected": expected, "tags": [q["type"]], "split": q["split"]})
Path(sys.argv[2]).write_text(json.dumps(suite, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
print(f"{len(suite)} casos")
