"""Состояние графа. Плоское и сериализуемое — иначе checkpointer бесполезен."""

from __future__ import annotations

from typing import Annotated, TypedDict

from app.domain import Chunk, Intent, ProposedAction


def _last(_old, new):  # noqa: ANN001
    """Редьюсер: последняя запись выигрывает. Явно, чтобы не гадать при мерже веток."""
    return new


class AgentState(TypedDict, total=False):
    question: str
    intent: Annotated[Intent | None, _last]
    chunks: Annotated[list[Chunk], _last]
    retrieval_failed: Annotated[bool, _last]
    proposed_action: Annotated[ProposedAction | None, _last]
    approved: Annotated[bool | None, _last]
    executed_id: Annotated[str | None, _last]
    answer: Annotated[str, _last]
    citations: Annotated[list[str], _last]
    grounded: Annotated[bool, _last]
    degraded: Annotated[bool, _last]
