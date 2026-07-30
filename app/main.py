"""HTTP-слой. Тонкий: вся логика — в графе, здесь только транспорт.

Два эндпоинта отражают ровно ту асимметрию, ради которой всё построено:
/ask отвечает сразу, /act останавливается и ждёт человека.
"""

from __future__ import annotations

import uuid

from fastapi import FastAPI
from pydantic import BaseModel, Field

from app.adapters.inmemory import InMemoryActionSink, ScriptedChat, StaticRetriever
from app.graph.build import build_graph
from app.settings import Settings

settings = Settings()


def build_runtime():
    if settings.mode == "live":  # pragma: no cover — требует ключей и БД
        from openai import OpenAI

        from app.adapters.openai_chat import OpenAIChat
        from app.adapters.pgvector_retriever import PgVectorRetriever

        client = OpenAI(api_key=settings.openai_api_key)
        chat = OpenAIChat(client, model=settings.openai_model)
        retriever = PgVectorRetriever(settings.database_url, client, tenant_id=settings.tenant_id)
        sink = InMemoryActionSink()
        return chat, retriever, sink
    return ScriptedChat(), StaticRetriever(), InMemoryActionSink()


chat, retriever, sink = build_runtime()
graph = build_graph(chat=chat, retriever=retriever, sink=sink)

app = FastAPI(title="owner-agent", version="0.1.0")


class Ask(BaseModel):
    question: str = Field(min_length=1)
    thread_id: str | None = None


class Confirm(BaseModel):
    thread_id: str
    approved: bool


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok", "mode": settings.mode}


@app.post("/ask")
def ask(body: Ask) -> dict:
    thread_id = body.thread_id or str(uuid.uuid4())
    config = {"configurable": {"thread_id": thread_id}}
    result = graph.invoke({"question": body.question}, config)

    if "__interrupt__" in result:
        pending = result["__interrupt__"][0].value
        return {
            "thread_id": thread_id,
            "status": "awaiting_confirmation",
            "proposed_action": pending,
        }
    return {
        "thread_id": thread_id,
        "status": "answered",
        "answer": result.get("answer", ""),
        "citations": result.get("citations", []),
        "degraded": result.get("degraded", False),
    }


@app.post("/confirm")
def confirm(body: Confirm) -> dict:
    from langgraph.types import Command

    config = {"configurable": {"thread_id": body.thread_id}}
    result = graph.invoke(Command(resume={"approved": body.approved}), config)
    return {
        "thread_id": body.thread_id,
        "status": "executed" if result.get("executed_id") else "declined",
        "answer": result.get("answer", ""),
        "action_id": result.get("executed_id"),
    }
