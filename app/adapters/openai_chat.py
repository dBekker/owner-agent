"""Прод-реализация Chat поверх OpenAI.

Промпты живут здесь, а не в графе: промпт — продуктовая логика конкретного
адаптера, инварианты — код узла. Если промпт перестанет ставить ссылки,
это поймает не ревьюер, а узел answer (см. app/graph/nodes.py).
"""

from __future__ import annotations

import json
from collections.abc import Sequence

from app.domain import ActionKind, Chunk, Intent, ProposedAction

CLASSIFY_PROMPT = """Определи намерение владельца бизнеса.
Ответь одним словом: ask (вопрос по документам), act (просит что-то сделать),
out_of_scope (не относится ни к документам, ни к задачам и встречам)."""

ANSWER_PROMPT = """Ты отвечаешь владельцу бизнеса строго по приведённым фрагментам его документов.

Правила:
- Каждое фактическое утверждение сопровождай ссылкой в формате [doc:<doc_id>].
- Используй только те doc_id, которые есть во фрагментах ниже.
- Если во фрагментах нет ответа, так и скажи. Не предполагай.

Фрагменты:
{context}"""

PROPOSE_PROMPT = """Сформулируй одно действие по просьбе владельца.
Верни JSON: {"kind": "create_task"|"schedule_meeting", "summary": "...", "payload": {...}}
Не выполняй действие — только опиши его."""


class OpenAIChat:
    def __init__(self, client, *, model: str = "gpt-4o-mini", temperature: float = 0.0):
        self._client = client
        self._model = model
        self._temperature = temperature

    def _complete(self, system: str, user: str) -> str:
        response = self._client.chat.completions.create(
            model=self._model,
            temperature=self._temperature,
            messages=[
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
        )
        return response.choices[0].message.content or ""

    def classify(self, question: str) -> Intent:
        raw = self._complete(CLASSIFY_PROMPT, question).strip().lower()
        try:
            return Intent(raw)
        except ValueError:
            # Модель ответила не по формату — не гадаем, уходим в самый узкий путь.
            return Intent.OUT_OF_SCOPE

    def answer(self, question: str, chunks: Sequence[Chunk]) -> str:
        context = "\n\n".join(f"[doc:{c.doc_id}] {c.title}\n{c.text}" for c in chunks)
        return self._complete(ANSWER_PROMPT.format(context=context), question)

    def propose(self, question: str) -> ProposedAction:
        raw = self._complete(PROPOSE_PROMPT, question)
        try:
            data = json.loads(raw)
            kind = ActionKind(data["kind"])
            summary = str(data["summary"]).strip()
            payload = {str(k): str(v) for k, v in dict(data.get("payload", {})).items()}
        except (json.JSONDecodeError, KeyError, ValueError) as exc:
            raise ValueError(f"model returned unusable action: {raw!r}") from exc
        return ProposedAction(kind=kind, summary=summary, payload=payload)
