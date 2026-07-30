"""Узлы графа.

Правило, которого держится весь модуль: узел не доверяет тому, что ему вернула
модель. Всё, что модель утверждает, проверяется кодом до того, как попадёт
пользователю или в побочный эффект.
"""

from __future__ import annotations

import re

from langgraph.types import interrupt

from app.domain import Intent
from app.ports import ActionSink, Chat, RetrievalError, Retriever

MIN_SCORE = 0.30
"""Порог релевантности. Ниже — считаем, что не нашли, а не «нашли плохо»."""

CITATION_RE = re.compile(r"\[doc:([A-Za-z0-9_\-./]+)\]")

NOT_FOUND = (
    "В ваших документах я этого не нашёл. Могу ответить, если загрузите "
    "соответствующий документ, — но выдумывать не буду."
)
DEGRADED = (
    "Сейчас не могу обратиться к вашим документам — поиск недоступен. "
    "Отвечу, как только он поднимется; предполагать не стану."
)
UNGROUNDED = (
    "Не могу подтвердить ответ вашими документами, поэтому не даю его. "
    "Уточните вопрос или загрузите нужный документ."
)
OUT_OF_SCOPE = "Это вне моей зоны: я работаю только с вашими документами, задачами и встречами."
DECLINED = "Ок, ничего не делаю."


def extract_citations(text: str) -> list[str]:
    """Вытащить упомянутые doc_id из ответа модели в порядке появления."""
    seen: list[str] = []
    for doc_id in CITATION_RE.findall(text):
        if doc_id not in seen:
            seen.append(doc_id)
    return seen


def make_classify(chat: Chat):
    def classify(state):
        return {"intent": chat.classify(state["question"])}

    return classify


def make_retrieve(retriever: Retriever):
    def retrieve(state):
        try:
            found = list(retriever.search(state["question"]))
        except RetrievalError:
            # Отказ retrieval — не 500 и не «сейчас придумаю». См. AC-1.4.
            return {"chunks": [], "retrieval_failed": True}
        relevant = [c for c in found if c.score >= MIN_SCORE]
        return {"chunks": relevant, "retrieval_failed": False}

    return retrieve


def make_answer(chat: Chat):
    def answer(state):
        chunks = state.get("chunks", [])
        raw = chat.answer(state["question"], chunks)

        allowed = {c.doc_id for c in chunks}
        cited = extract_citations(raw)
        invented = [d for d in cited if d not in allowed]

        if invented or not cited:
            # Модель либо сослалась на документ, которого ей не давали,
            # либо не сослалась ни на что. И то и другое — не ответ. AC-1.1, AC-1.3.
            return {
                "answer": UNGROUNDED,
                "citations": [],
                "grounded": False,
                "degraded": False,
            }

        return {"answer": raw, "citations": cited, "grounded": True, "degraded": False}

    return answer


def not_found(state):
    return {"answer": NOT_FOUND, "citations": [], "grounded": True, "degraded": False}


def degraded(state):
    return {"answer": DEGRADED, "citations": [], "grounded": True, "degraded": True}


def refuse(state):
    return {"answer": OUT_OF_SCOPE, "citations": [], "grounded": True, "degraded": False}


def make_propose(chat: Chat):
    def propose(state):
        return {"proposed_action": chat.propose(state["question"])}

    return propose


def confirm(state):
    """Единственная точка, где граф останавливается и ждёт человека.

    Ни один побочный эффект не может произойти раньше этого узла — не по
    договорённости, а по топологии графа. См. AC-2.1 и AC-2.2.
    """
    action = state["proposed_action"]
    decision = interrupt(
        {
            "kind": action.kind.value,
            "summary": action.summary,
            "payload": action.payload,
            "idempotency_key": action.idempotency_key,
        }
    )
    approved = bool(decision.get("approved")) if isinstance(decision, dict) else bool(decision)
    return {"approved": approved}


def make_execute(sink: ActionSink):
    def execute(state):
        action = state["proposed_action"]
        action_id = sink.execute(action)
        return {
            "executed_id": action_id,
            "answer": f"Готово: {action.summary} (id {action_id}).",
            "citations": [],
            "grounded": True,
            "degraded": False,
        }

    return execute


def declined(state):
    return {"answer": DECLINED, "citations": [], "grounded": True, "degraded": False}


# --- маршрутизация -----------------------------------------------------------


def route_intent(state) -> str:
    intent = state.get("intent")
    if intent is Intent.ASK:
        return "retrieve"
    if intent is Intent.ACT:
        return "propose"
    return "refuse"


def route_after_retrieve(state) -> str:
    if state.get("retrieval_failed"):
        return "degraded"
    if not state.get("chunks"):
        return "not_found"
    return "answer"


def route_after_confirm(state) -> str:
    return "execute" if state.get("approved") else "declined"
