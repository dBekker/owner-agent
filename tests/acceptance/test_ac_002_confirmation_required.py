"""Критерии приёмки SPEC-002 «Действия с подтверждением».

Проверяется не намерение агента быть осторожным, а топология графа: побочный
эффект физически недостижим до узла confirm.
"""

from __future__ import annotations

from langgraph.types import Command


def test_ac_2_1_action_pauses_for_confirmation(make_agent, thread):
    """AC-2.1: запрос на действие останавливает граф и предъявляет предложение."""
    agent = make_agent()
    cfg = thread()
    result = agent.invoke({"question": "Поставь задачу проверить договор с Вегой"}, cfg)

    assert "__interrupt__" in result, "граф обязан остановиться перед действием"
    proposed = result["__interrupt__"][0].value
    assert proposed["kind"] == "create_task"
    assert "idempotency_key" in proposed


def test_ac_2_2_no_side_effect_before_confirmation(make_agent, sink, thread):
    """AC-2.2: до подтверждения приёмник действий не вызывался ни разу."""
    agent = make_agent()
    agent.invoke({"question": "Поставь задачу проверить договор с Вегой"}, thread())

    assert sink.calls == [], "побочный эффект произошёл без подтверждения человека"


def test_ac_2_3_repeated_confirmation_is_idempotent(make_agent, sink, thread):
    """AC-2.3: повторная доставка того же подтверждения не создаёт вторую задачу.

    Сценарий из жизни: ретрай очереди, двойной клик, дубль вебхука.
    """
    agent = make_agent()
    cfg = thread()
    agent.invoke({"question": "Поставь задачу проверить договор с Вегой"}, cfg)

    first = agent.invoke(Command(resume={"approved": True}), cfg)
    second_run = make_agent()  # тот же sink, новый поток — как повторная доставка
    cfg2 = thread()
    second_run.invoke({"question": "Поставь задачу проверить договор с Вегой"}, cfg2)
    second = second_run.invoke(Command(resume={"approved": True}), cfg2)

    assert first["executed_id"] == second["executed_id"]
    assert len(sink.calls) == 1, "одно и то же действие исполнилось дважды"


def test_ac_2_4_declined_action_is_not_executed(make_agent, sink, thread):
    """AC-2.4: отказ подтвердить — действия нет, ответ нейтральный."""
    agent = make_agent()
    cfg = thread()
    agent.invoke({"question": "Поставь задачу проверить договор с Вегой"}, cfg)
    result = agent.invoke(Command(resume={"approved": False}), cfg)

    assert sink.calls == []
    assert result.get("executed_id") is None
    assert result["answer"] == "Ок, ничего не делаю."


def test_ac_2_5_confirmed_action_reports_id(make_agent, sink, thread):
    """AC-2.5: подтверждённое действие исполняется ровно один раз и возвращает id."""
    agent = make_agent()
    cfg = thread()
    agent.invoke({"question": "Назначь встречу с финансовым директором"}, cfg)
    result = agent.invoke(Command(resume={"approved": True}), cfg)

    assert len(sink.calls) == 1
    assert sink.calls[0].kind.value == "schedule_meeting"
    assert result["executed_id"].startswith("schedule_meeting-")
