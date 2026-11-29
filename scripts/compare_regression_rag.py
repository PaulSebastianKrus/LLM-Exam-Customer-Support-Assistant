from __future__ import annotations

import sys
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from src.config import Settings
from src.ollama_client import OllamaClient
from src.prediction_experiment import run_comparison


def main() -> None:
    settings = Settings()
    report_path = PROJECT_ROOT / "reports" / "regression_vs_local_llm_rag.md"
    report = run_comparison(
        OllamaClient(settings.ollama_base_url),
        settings.chat_model,
        settings.embed_model,
        report_path,
    )
    print(report)
    print(f"\nSaved report to {report_path.relative_to(PROJECT_ROOT)}")


if __name__ == "__main__":
    main()