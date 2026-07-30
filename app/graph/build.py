"""Сборка графа.

Граф собирается из портов, а не из конкретных реализаций, — поэтому один и тот
же граф работает и в проде (OpenAI + pgvector), и в тестах (детерминированные
подделки). Тесты проверяют ровно тот код, который поедет в прод.
"""

from __future__ import annotations

from langgraph.checkpoint.memory import MemorySaver
from langgraph.checkpoint.serde.jsonplus import JsonPlusSerializer
from langgraph.graph import END, START, StateGraph

from app.domain import ActionKind, Chunk, Intent, ProposedAction
from app.graph import nodes
from app.graph.state import AgentState
from app.ports import ActionSink, Chat, Retriever

# Типы состояния, которые checkpointer имеет право десериализовать. Список явный:
# по умолчанию LangGraph это только предупреждает, но в будущих версиях начнёт
# блокировать, а неявная десериализация произвольных классов — это дыра.
CHECKPOINT_TYPES = (Intent, ActionKind, ProposedAction, Chunk)


def default_checkpointer() -> MemorySaver:
    return MemorySaver(serde=JsonPlusSerializer(allowed_msgpack_modules=CHECKPOINT_TYPES))


def build_graph(*, chat: Chat, retriever: Retriever, sink: ActionSink, checkpointer=None):
    g = StateGraph(AgentState)

    g.add_node("classify", nodes.make_classify(chat))
    g.add_node("retrieve", nodes.make_retrieve(retriever))
    g.add_node("answer", nodes.make_answer(chat))
    g.add_node("not_found", nodes.not_found)
    g.add_node("degraded", nodes.degraded)
    g.add_node("refuse", nodes.refuse)
    g.add_node("propose", nodes.make_propose(chat))
    g.add_node("confirm", nodes.confirm)
    g.add_node("execute", nodes.make_execute(sink))
    g.add_node("declined", nodes.declined)

    g.add_edge(START, "classify")
    g.add_conditional_edges(
        "classify",
        nodes.route_intent,
        {"retrieve": "retrieve", "propose": "propose", "refuse": "refuse"},
    )
    g.add_conditional_edges(
        "retrieve",
        nodes.route_after_retrieve,
        {"answer": "answer", "not_found": "not_found", "degraded": "degraded"},
    )
    g.add_edge("propose", "confirm")
    g.add_conditional_edges(
        "confirm",
        nodes.route_after_confirm,
        {"execute": "execute", "declined": "declined"},
    )

    for terminal in ("answer", "not_found", "degraded", "refuse", "execute", "declined"):
        g.add_edge(terminal, END)

    # Прерывание на confirm требует персистентности состояния между запросами.
    # В проде — Postgres-checkpointer, в тестах и локально хватает памяти.
    return g.compile(checkpointer=checkpointer or default_checkpointer())
