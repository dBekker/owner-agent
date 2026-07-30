"""Критерии приёмки SPEC-001 «Ответ по документам собственника».

Каждый тест назван по идентификатору критерия из spec/001-answer-over-documents.md.
Тесты написаны до реализации узлов — история коммитов это показывает.
"""

from __future__ import annotations

from app.graph.nodes import DEGRADED, NOT_FOUND, UNGROUNDED


def test_ac_1_1_answer_carries_citations(make_agent, thread):
    """AC-1.1: фактический ответ содержит хотя бы одну ссылку на источник."""
    agent = make_agent()
    result = agent.invoke({"question": "Какой срок действия договора с Вегой?"}, thread())

    assert result["citations"], "ответ без ссылок на документы не принимается"
    assert result["grounded"] is True
    assert "contract-vega" in result["citations"]


def test_ac_1_2_no_hits_means_no_answer(make_agent, thread):
    """AC-1.2: если релевантных фрагментов нет — честное «не нашёл», не догадка."""
    agent = make_agent()
    result = agent.invoke({"question": "Какой регламент утилизации космического мусора?"}, thread())

    assert result["answer"] == NOT_FOUND
    assert result["citations"] == []


def test_ac_1_3_invented_citation_is_rejected(make_agent, thread):
    """AC-1.3: ссылка на документ, которого модели не давали, обнуляет ответ.

    Это главный тест репозитория. Модель здесь врёт намеренно; защита обязана
    жить в коде узла, а не в формулировке промпта — промпт можно случайно
    переписать, тест переписать молча нельзя.
    """
    agent = make_agent(
        answer_template="Согласно вашему регламенту это разрешено [doc:policy-9999]."
    )
    result = agent.invoke({"question": "Какой регламент согласования расходов?"}, thread())

    assert result["answer"] == UNGROUNDED
    assert result["citations"] == []
    assert result["grounded"] is False


def test_ac_1_3b_answer_without_any_citation_is_rejected(make_agent, thread):
    """AC-1.3: ответ вообще без ссылок — тоже не ответ."""
    agent = make_agent(answer_template="Да, конечно, это разрешено.")
    result = agent.invoke({"question": "Какой регламент согласования расходов?"}, thread())

    assert result["grounded"] is False
    assert result["answer"] == UNGROUNDED


def test_ac_1_4_retrieval_failure_degrades_not_crashes(make_agent, thread):
    """AC-1.4: отказ retrieval — деградация с честной формулировкой, не исключение."""
    agent = make_agent(retrieval_fails=True)
    result = agent.invoke({"question": "Какой срок действия договора с Вегой?"}, thread())

    assert result["answer"] == DEGRADED
    assert result["degraded"] is True
    assert result["citations"] == []


def test_ac_1_5_out_of_scope_never_touches_retrieval(make_agent, thread):
    """AC-1.5: вопрос вне домена отсекается до поиска и до вызова инструментов."""
    agent = make_agent()
    result = agent.invoke({"question": "Кто выиграл вчерашний матч?"}, thread())

    assert result["citations"] == []
    assert "вне моей зоны" in result["answer"]
