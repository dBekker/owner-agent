from __future__ import annotations

from app.domain import ActionKind, ProposedAction
from app.graph.nodes import extract_citations


def test_idempotency_key_is_stable_for_same_content():
    a = ProposedAction(ActionKind.CREATE_TASK, "проверить договор", {"due": "2026-08-01"})
    b = ProposedAction(ActionKind.CREATE_TASK, "проверить договор", {"due": "2026-08-01"})

    assert a.idempotency_key == b.idempotency_key


def test_idempotency_key_ignores_payload_order():
    a = ProposedAction(ActionKind.CREATE_TASK, "x", {"a": "1", "b": "2"})
    b = ProposedAction(ActionKind.CREATE_TASK, "x", {"b": "2", "a": "1"})

    assert a.idempotency_key == b.idempotency_key


def test_idempotency_key_changes_with_content():
    a = ProposedAction(ActionKind.CREATE_TASK, "проверить договор")
    b = ProposedAction(ActionKind.CREATE_TASK, "расторгнуть договор")

    assert a.idempotency_key != b.idempotency_key


def test_extract_citations_keeps_order_and_dedupes():
    text = "Первое [doc:a]. Второе [doc:b]. Снова [doc:a]."

    assert extract_citations(text) == ["a", "b"]


def test_extract_citations_ignores_malformed_markers():
    assert extract_citations("см. [doc: ] и (doc:x) и [document:y]") == []
