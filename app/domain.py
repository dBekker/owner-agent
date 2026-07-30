"""Доменные модели. Ничего не знают ни про LLM, ни про БД, ни про HTTP."""

from __future__ import annotations

import hashlib
from dataclasses import dataclass, field
from enum import StrEnum


class Intent(StrEnum):
    ASK = "ask"
    ACT = "act"
    OUT_OF_SCOPE = "out_of_scope"


class ActionKind(StrEnum):
    CREATE_TASK = "create_task"
    SCHEDULE_MEETING = "schedule_meeting"


@dataclass(frozen=True)
class Chunk:
    """Фрагмент документа собственника, найденный retrieval-слоем."""

    doc_id: str
    title: str
    text: str
    score: float


@dataclass(frozen=True)
class ProposedAction:
    """Действие, предложенное агентом. До подтверждения человеком не исполняется."""

    kind: ActionKind
    summary: str
    payload: dict[str, str] = field(default_factory=dict)

    @property
    def idempotency_key(self) -> str:
        """Стабильный ключ: одно и то же предложение не должно исполниться дважды.

        Считается от содержания действия, а не от времени, — поэтому повторная
        доставка того же подтверждения (ретрай, двойной клик, дубль в очереди)
        попадает в тот же ключ. См. AC-2.3 в spec/002.
        """
        material = "|".join(
            [self.kind.value, self.summary, *(f"{k}={v}" for k, v in sorted(self.payload.items()))]
        )
        return hashlib.sha256(material.encode("utf-8")).hexdigest()[:32]


@dataclass(frozen=True)
class Answer:
    """Ответ агента. citations — только те doc_id, которые реально были в контексте."""

    text: str
    citations: tuple[str, ...] = ()
    grounded: bool = True
    degraded: bool = False
