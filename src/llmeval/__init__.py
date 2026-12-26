"""llmeval: avaliação, comparação estatística e portão de regressão para sistemas LLM/RAG."""

from .compare import Comparison, compare_runs
from .runner import Run, run_suite
from .types import Case, Output

__all__ = ["Case", "Comparison", "Output", "Run", "compare_runs", "run_suite"]
__version__ = "0.1.0"
