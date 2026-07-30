"""Порты — границы системы.

Всё, что медленное, платное или недетерминированное (модель, векторный поиск,
внешний трекер задач), живёт за Protocol. Из этого следует главное свойство
репозитория: граф целиком проверяется тестами без сети, без БД и без ключей.

Решение зафиксировано в docs/decisions/0002.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Protocol

from app.domain import Chunk, Intent, ProposedAction


class RetrievalError(RuntimeError):
    """Retrieval-слой недоступен или ответил ошибкой."""


class Retriever(Protocol):
    def search(self, query: str, *, limit: int = 5) -> Sequence[Chunk]:
        """Вернуть релевантные фрагменты. Бросает RetrievalError при отказе."""
        ...


class Chat(Protocol):
    def classify(self, question: str) -> Intent:
        """Определить намерение пользователя."""
        ...

    def answer(self, question: str, chunks: Sequence[Chunk]) -> str:
        """Сформулировать ответ строго по переданным фрагментам."""
        ...

    def propose(self, question: str) -> ProposedAction:
        """Предложить действие. Исполнение — не здесь: только предложение."""
        ...


class ActionSink(Protocol):
    def execute(self, action: ProposedAction) -> str:
        """Исполнить подтверждённое действие. Обязан быть идемпотентным
        по action.idempotency_key и возвращать один и тот же id."""
        ...
