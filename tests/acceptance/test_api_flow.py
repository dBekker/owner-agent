"""Сквозной HTTP-сценарий: тот же контракт, что увидит клиент.

Прогоняется поверх demo-адаптеров — без сети, БД и ключей, поэтому живёт в CI.
"""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from app.main import app


@pytest.fixture
def client():
    with TestClient(app) as c:
        yield c


def test_health(client):
    assert client.get("/health").json()["status"] == "ok"


def test_ask_returns_grounded_answer(client):
    body = client.post("/ask", json={"question": "Какой срок действия договора с Вегой?"}).json()

    assert body["status"] == "answered"
    assert "contract-vega" in body["citations"]


def test_act_requires_confirmation_then_executes(client):
    started = client.post("/ask", json={"question": "Поставь задачу проверить договор"}).json()
    assert started["status"] == "awaiting_confirmation"
    assert started["proposed_action"]["kind"] == "create_task"

    done = client.post(
        "/confirm", json={"thread_id": started["thread_id"], "approved": True}
    ).json()

    assert done["status"] == "executed"
    assert done["action_id"]


def test_act_can_be_declined(client):
    started = client.post("/ask", json={"question": "Поставь задачу закрыть квартал"}).json()
    done = client.post(
        "/confirm", json={"thread_id": started["thread_id"], "approved": False}
    ).json()

    assert done["status"] == "declined"
    assert done["action_id"] is None
