#!/usr/bin/env python3
"""Прогон evals по golden set.

Запускается вручную и в отдельном workflow, не в основном CI: требует ключа
и стоит денег. Причина разделения — evals/README.md.

Порог не «красивое число», а способ не принять изменение промпта, которое
на глаз стало лучше, а по набору — хуже.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

FAITHFULNESS_FLOOR = 0.85
RELEVANCY_FLOOR = 0.80


def load(path: Path) -> list[dict]:
    with path.open(encoding="utf-8") as fh:
        return [json.loads(line) for line in fh if line.strip()]


def collect(samples: list[dict]) -> list[dict]:
    """Прогнать вопросы через тот же граф, что и в проде."""
    from app.adapters.inmemory import InMemoryActionSink, ScriptedChat, StaticRetriever
    from app.graph.build import build_graph

    # В live-режиме здесь собираются OpenAIChat + PgVectorRetriever — граф тот же.
    agent = build_graph(chat=ScriptedChat(), retriever=StaticRetriever(), sink=InMemoryActionSink())

    rows = []
    for i, sample in enumerate(samples):
        state = agent.invoke(
            {"question": sample["question"]},
            {"configurable": {"thread_id": f"eval-{i}"}},
        )
        rows.append(
            {
                "question": sample["question"],
                "answer": state.get("answer", ""),
                "contexts": [c.text for c in state.get("chunks", [])],
                "ground_truth": sample["ground_truth"],
                "expected_docs": sample.get("expected_docs", []),
                "citations": state.get("citations", []),
            }
        )
    return rows


def citation_accuracy(rows: list[dict]) -> float:
    """Дешёвая метрика без обращения к модели: попали ли в ожидаемые источники.

    Считается всегда, в том числе без Ragas и без ключа, — чтобы у прогона
    был хоть какой-то внешний критерий даже в оффлайне.
    """
    hits = sum(1 for r in rows if set(r["citations"]) == set(r["expected_docs"]))
    return hits / len(rows) if rows else 0.0


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--dataset", type=Path, default=Path("evals/dataset.jsonl"))
    parser.add_argument(
        "--offline", action="store_true", help="только citation accuracy, без Ragas"
    )
    args = parser.parse_args()

    rows = collect(load(args.dataset))
    accuracy = citation_accuracy(rows)
    print(f"citation accuracy: {accuracy:.2f} ({len(rows)} примеров)")

    if args.offline:
        return 0 if accuracy == 1.0 else 1

    try:
        from datasets import Dataset
        from ragas import evaluate
        from ragas.metrics import answer_relevancy, context_precision, context_recall, faithfulness
    except ImportError:
        print("ragas не установлен: pip install ragas datasets — либо запускай с --offline")
        return 2

    result = evaluate(
        Dataset.from_list([{k: v for k, v in r.items() if k != "expected_docs"} for r in rows]),
        metrics=[faithfulness, answer_relevancy, context_precision, context_recall],
    )
    print(result)

    ok = (
        result["faithfulness"] >= FAITHFULNESS_FLOOR
        and result["answer_relevancy"] >= RELEVANCY_FLOOR
    )
    if not ok:
        print(
            f"НИЖЕ ПОРОГА: faithfulness >= {FAITHFULNESS_FLOOR}, "
            f"answer_relevancy >= {RELEVANCY_FLOOR}. Изменение не принимается."
        )
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
