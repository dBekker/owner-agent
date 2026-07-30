"""Детерминированные реализации портов.

Используются тестами и режимом `make run-demo` — поднять систему и потрогать её
можно без ключей, без БД и без сети. Это не «моки ради моков»: адаптеры держат
тот же контракт, что и прод-реализации, включая идемпотентность и отказы.
"""

from __future__ import annotations

from collections.abc import Sequence

from app.domain import ActionKind, Chunk, Intent, ProposedAction
from app.ports import RetrievalError

ACT_MARKERS = ("поставь", "создай задач", "назначь", "запланируй", "напомни")
SCOPE_MARKERS = (
    "договор",
    "регламент",
    "отчёт",
    "отчет",
    "задач",
    "встреч",
    "оборот",
    "выручк",
    "сотрудник",
    "поставь",
    "назначь",
    "запланируй",
    "напомни",
    "политик",
    # «расход» и «соглас» добавлены после первого прогона evals: классификатор
    # отправлял вопрос про согласование расходов в out_of_scope. Чинили код,
    # а не набор — см. evals/README.md.
    "расход",
    "соглас",
)


class StaticRetriever:
    """Поиск по фиксированному корпусу. Скор — доля совпавших слов запроса."""

    def __init__(self, corpus: Sequence[Chunk] | None = None, *, fail: bool = False):
        self._corpus = list(corpus or DEMO_CORPUS)
        self._fail = fail

    def search(self, query: str, *, limit: int = 5) -> list[Chunk]:
        if self._fail:
            raise RetrievalError("retrieval backend unavailable")
        terms = {t.strip(".,?!").lower() for t in query.split() if len(t) > 3}
        scored: list[Chunk] = []
        for chunk in self._corpus:
            haystack = f"{chunk.title} {chunk.text}".lower()
            hits = sum(1 for t in terms if t[:6] in haystack)
            score = hits / max(len(terms), 1)
            if score > 0:
                scored.append(
                    Chunk(doc_id=chunk.doc_id, title=chunk.title, text=chunk.text, score=score)
                )
        scored.sort(key=lambda c: c.score, reverse=True)
        return scored[:limit]


class ScriptedChat:
    """Модель-заглушка с предсказуемым поведением.

    `answer_template` позволяет тесту заставить «модель» соврать — сослаться на
    документ, которого ей не давали. Именно так проверяется, что защита от
    выдуманных цитат живёт в коде, а не в промпте.
    """

    def __init__(self, *, answer_template: str | None = None):
        self._answer_template = answer_template

    def classify(self, question: str) -> Intent:
        q = question.lower()
        if any(m in q for m in ACT_MARKERS):
            return Intent.ACT
        if any(m in q for m in SCOPE_MARKERS):
            return Intent.ASK
        return Intent.OUT_OF_SCOPE

    def answer(self, question: str, chunks: Sequence[Chunk]) -> str:
        if self._answer_template is not None:
            return self._answer_template
        if not chunks:
            return "Нет данных."
        top = chunks[0]
        return f"{top.text} [doc:{top.doc_id}]"

    def propose(self, question: str) -> ProposedAction:
        q = question.lower()
        kind = (
            ActionKind.SCHEDULE_MEETING
            if "встреч" in q or "назнач" in q
            else ActionKind.CREATE_TASK
        )
        return ProposedAction(kind=kind, summary=question.strip(), payload={"source": "chat"})


class InMemoryActionSink:
    """Идемпотентный приёмник действий: ключ уже виден — возвращаем прежний id."""

    def __init__(self):
        self.calls: list[ProposedAction] = []
        self._by_key: dict[str, str] = {}

    def execute(self, action: ProposedAction) -> str:
        key = action.idempotency_key
        if key in self._by_key:
            return self._by_key[key]
        action_id = f"{action.kind.value}-{len(self._by_key) + 1}"
        self._by_key[key] = action_id
        self.calls.append(action)
        return action_id


DEMO_CORPUS: tuple[Chunk, ...] = (
    Chunk(
        doc_id="policy-2026-01",
        title="Регламент согласования расходов",
        text="Расходы свыше 500 000 ₽ согласовывает собственник лично, ниже — финансовый директор.",
        score=1.0,
    ),
    Chunk(
        doc_id="contract-vega",
        title="Договор с ООО «Вега»",
        text="Срок действия договора — до 31 декабря 2026 года, пролонгация автоматическая.",
        score=1.0,
    ),
    Chunk(
        doc_id="report-q2",
        title="Отчёт за второй квартал",
        text="Выручка за квартал выросла на 12%, основной вклад дало направление подписок.",
        score=1.0,
    ),
)
