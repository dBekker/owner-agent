.PHONY: help install test test-ac lint check run-demo evals docker-up

help:
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | awk 'BEGIN {FS=":.*?## "}; {printf "  \033[36m%-12s\033[0m %s\n", $$1, $$2}'

install:  ## Поставить зависимости для разработки
	pip install -e ".[dev]"

test:  ## Все тесты (без сети, БД и ключей)
	pytest

test-ac:  ## Только критерии приёмки из spec/
	pytest tests/acceptance -v

lint:  ## Статические проверки
	ruff check app tests evals
	ruff format --check app tests evals

check: lint test  ## Приёмка. Это и есть ответ на вопрос «готово?»

run-demo:  ## Поднять API на детерминированных адаптерах, без ключей
	OWNER_AGENT_MODE=demo uvicorn app.main:app --reload --port 8000

evals:  ## Прогон golden set (нужен OPENAI_API_KEY; --offline — без него)
	python evals/run_evals.py --dataset evals/dataset.jsonl

docker-up:  ## Postgres с pgvector + приложение
	docker compose up --build
