# owner-agent

Ассистент собственника бизнеса: отвечает на вопросы по его документам и
предлагает действия — задачу, встречу, — которые исполняются только после
явного подтверждения человеком.

> **Про что этот репозиторий на самом деле.**
> Продукт здесь маленький и намеренно неамбициозный. Показать я хочу не его,
> а порядок работы: спека до кода → критерии приёмки → тесты → код → приёмка по
> внешнему критерию. Прототип агента на LangGraph собирается за вечер; сложность
> начинается там, где такую систему нужно поддерживать через год. Всё, что ниже,
> про вторую часть.

## Что он умеет — и, что важнее, чего не делает

- Отвечает по документам **со ссылкой на источник**. Без ссылки ответ не отдаётся.
- Умеет **не ответить**: «не нашёл в ваших документах» — это результат, а не сбой.
- Отличает «не нашлось» от «поиск лёг» — это разные ответы пользователю.
- Предлагает действие и **останавливается**. Побочный эффект без человека невозможен.
- Не создаёт дубль при повторном подтверждении.

## Попробовать за минуту

Без ключей, без БД, без сети — режим `demo` собирает граф на детерминированных
адаптерах:

```bash
make install
make run-demo
```

```bash
curl -s localhost:8000/ask -H 'content-type: application/json' \
  -d '{"question":"Какой срок действия договора с Вегой?"}'
```
```json
{
  "status": "answered",
  "answer": "Срок действия договора — до 31 декабря 2026 года, пролонгация автоматическая. [doc:contract-vega]",
  "citations": ["contract-vega"],
  "degraded": false
}
```

Вопрос, ответа на который в документах нет:
```json
{
  "status": "answered",
  "answer": "В ваших документах я этого не нашёл. Могу ответить, если загрузите соответствующий документ, — но выдумывать не буду.",
  "citations": []
}
```

Запрос действия — граф останавливается:
```json
{
  "status": "awaiting_confirmation",
  "thread_id": "12f43a41-…",
  "proposed_action": {
    "kind": "create_task",
    "summary": "Поставь задачу проверить договор с Вегой",
    "idempotency_key": "2b84d5915ffc0ce35b4593c895943937"
  }
}
```

И только после `POST /confirm` с `approved: true` появляется `action_id`.

## Порядок, в котором это писалось

| Шаг | Артефакт |
|---|---|
| 1. Спека и границы | [`spec/001`](spec/001-answer-over-documents.md), [`spec/002`](spec/002-actions-with-confirmation.md) |
| 2. Критерии приёмки | таблицы в спеках, по одному ID на критерий |
| 3. Тесты | [`tests/acceptance/`](tests/acceptance) — имя теста содержит ID критерия |
| 4. Код | [`app/`](app) — минимальный, который делает тесты зелёными |
| 5. Приёмка | `make check` — линт + тесты; для качества модели — [`evals/`](evals) |

История коммитов идёт в том же порядке. Раздел «**не делаем**» в спеке важнее
раздела «делаем»: именно он не даёт агенту расширить задачу, а мне — согласиться
на расширение.

## Три вещи, которые проверяются кодом, а не формулировкой промпта

**1. Модель не может сослаться на документ, которого не видела.**
В тесте модель врёт намеренно — ссылается на `policy-9999`, которого ей не давали:

```python
agent = make_agent(answer_template="Согласно вашему регламенту это разрешено [doc:policy-9999].")
result = agent.invoke({"question": "Какой регламент согласования расходов?"}, thread())

assert result["grounded"] is False          # ответ отброшен
assert result["citations"] == []
```

Промпт просит модель ссылаться только на выданные фрагменты. Промпт при
следующей итерации перепишут, и никто не заметит. Проверка живёт в узле
[`make_answer`](app/graph/nodes.py) — её молча не перепишешь.

**2. Побочный эффект недостижим в обход человека.**
Не по договорённости, а по топологии: `propose → confirm → {execute | declined}`.
Узел `confirm` вызывает `interrupt()` и отдаёт управление наружу. Пути из
`propose` в `execute` мимо `confirm` в графе не существует.

**3. Повторное подтверждение не создаёт второй эффект.**
Ключ идемпотентности считается от содержания действия, а не от времени, —
ретрай очереди, двойной клик и дубль вебхука попадают в один ключ. Обратная
сторона (два намеренно одинаковых действия схлопнутся) описана в
[`spec/002`](spec/002-actions-with-confirmation.md) как принятое ограничение,
а не забыта.

## Харнес для агентов

[`AGENTS.md`](AGENTS.md) — не документация для людей. Это то, что читают Claude
Code, Codex и Cursor перед изменением репозитория: порядок работы, границы
(что менять нельзя без разрешения), карта файлов, известные грабли и способ
проверить себя.

Ключевое решение, которое делает харнес работающим: LLM, векторный поиск и
приёмник действий спрятаны за `Protocol` в [`app/ports.py`](app/ports.py)
([ADR-0002](docs/decisions/0002-ports-for-llm-and-retrieval.md)). Из этого следует:

- `pytest` проходит **без сети, БД и ключей** — за полсекунды, значит его
  реально гоняют, а не отключают в CI;
- тест может заставить модель соврать по заказу;
- проверяется тот же граф, который поедет в прод: подменяются края, не середина.

Инструкция агенту заканчивается словами «не отчитывайся, что всё работает —
приведи вывод `make check`». Это и есть внешний критерий приёмки: «готово»
говорит харнес, а не агент.

## Evals — это не тесты

`tests/` отвечают на вопрос «система ведёт себя по спеке?»: детерминированно,
быстро, обязаны быть зелёными всегда. `evals/` отвечают на другой вопрос —
«модель отвечает хорошо?»: вероятностно, платно, меняется при смене модели или
стратегии чанкинга. Поэтому они разведены и запускаются по-разному.

Правило: **изменение промпта, модели или чанкинга принимается по дельте на
golden set, а не по паре запросов вручную.**

Живой пример из этого репозитория: первый offline-прогон дал `citation accuracy
0.60`. Оказалось, классификатор отправлял вопрос про согласование расходов в
`out_of_scope`. Починили классификатор, а не набор, — комментарий остался
[в коде](app/adapters/inmemory.py). Так это и должно работать: набор ловит код,
а не наоборот.

## Архитектура

```
classify ──ask──► retrieve ──► answer | not_found | degraded ──► END
    │
    ├──act──────► propose ──► confirm ──да──► execute ──► END
    │                            └────нет──► declined ─► END
    └──out_of_scope────────────► refuse ──────────────► END
```

Подробнее — [`docs/architecture.md`](docs/architecture.md). Решения и условия их
пересмотра — [`docs/decisions/`](docs/decisions).

**Стек:** Python 3.11, FastAPI, LangGraph, PostgreSQL + pgvector, Docker,
ruff + pytest в CI.

## Что здесь нарочно не сделано

Чтобы не пришлось выяснять это чтением кода:

- **Аутентификации нет.** Изоляция арендаторов — только `tenant_id` в запросе;
  прав внутри арендатора нет.
- **Метрики описаны, но не подключены** — список того, что стоит снимать, есть
  в `docs/architecture.md`. Sentry и Prometheus сюда не заводились.
- **Ingest документов** доведён до чанкинга; загрузка файлов и построение
  эмбеддингов в `live`-режиме не дописаны.
- **`live`-режим** (OpenAI + pgvector) написан и типизирован, но против
  реального Postgres в этом репозитории не прогонялся. Проверено то, что
  проверяется без ключей, — и об этом честнее сказать, чем сделать вид.
- **TTL незавершённого подтверждения** не задан — открытый вопрос в `spec/002`.
- **Корпус demo-документов синтетический**, три документа. Golden set тоже
  синтетический и намеренно крошечный: он показывает механику, а не заменяет
  реальные данные.

---

## English summary

A business owner's assistant: it answers questions over the owner's documents
and proposes actions — a task, a meeting — that are executed only after explicit
human confirmation.

The product is deliberately small. What this repository demonstrates is the
process: **spec → acceptance criteria → tests → code → external acceptance.**
An agent prototype on LangGraph takes an evening; the hard part starts when the
system has to be maintainable a year later.

Three properties are enforced by code rather than by prompt wording:

1. **The model cannot cite a document it was never given.** In the test the
   model lies on purpose; the guard lives in the graph node, because a prompt
   gets rewritten on the next iteration and nobody notices — a test cannot be
   rewritten silently.
2. **Side effects are unreachable without a human.** Not by convention, by graph
   topology: `propose → confirm → {execute | declined}`.
3. **Repeated confirmation produces no duplicate** — the idempotency key is
   derived from the action's content, not from time.

LLM, vector search and the action sink sit behind `Protocol` ports, so the whole
graph is tested **without network, database or API keys** — `pytest` runs in half
a second, which means it actually gets run. `AGENTS.md` is the context harness
that Claude Code, Codex and Cursor read before touching the repo; it ends with
"don't report that it works — show the output of `make check`".

Docs, specs and code comments are in Russian.

**Stack:** Python 3.11, FastAPI, LangGraph, PostgreSQL + pgvector, Docker,
ruff + pytest in CI.

## Лицензия

MIT.
