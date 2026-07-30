from __future__ import annotations

import uuid

import pytest

from app.adapters.inmemory import InMemoryActionSink, ScriptedChat, StaticRetriever
from app.graph.build import build_graph


@pytest.fixture
def sink() -> InMemoryActionSink:
    return InMemoryActionSink()


@pytest.fixture
def make_agent(sink):
    """Собрать граф с нужным поведением портов.

    Тест управляет тем, что «скажет модель» и «жив ли поиск», — и ничем больше.
    """

    def _make(*, answer_template: str | None = None, retrieval_fails: bool = False):
        return build_graph(
            chat=ScriptedChat(answer_template=answer_template),
            retriever=StaticRetriever(fail=retrieval_fails),
            sink=sink,
        )

    return _make


@pytest.fixture
def thread():
    return lambda: {"configurable": {"thread_id": str(uuid.uuid4())}}
