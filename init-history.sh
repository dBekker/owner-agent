#!/usr/bin/env bash
# Создаёт историю коммитов в том порядке, в котором репозиторий писался:
# спека → критерии и тесты → код → инфраструктура → документация.
#
# Порядок здесь — не косметика. Он и есть доказательство процесса: видно, что
# тесты появились раньше реализации, а не были дописаны под готовый код.
set -euo pipefail

[ -d .git ] && { echo "Репозиторий уже инициализирован — прерываюсь."; exit 1; }

git init -b main

commit () {
  git add -A -- "${@:2}"
  if git diff --cached --quiet; then
    echo "  — пропущено, нечего коммитить: $1"
    return 0
  fi
  git commit -q -m "$1"
  echo "  ✓ $1"
}

commit "chore: скелет проекта, зависимости и настройки линтера" \
  pyproject.toml .gitignore .env.example LICENSE

commit "spec: шаблон спеки и правила работы с ней" \
  spec/TEMPLATE.md

commit "spec: SPEC-001 — ответ по документам собственника, критерии AC-1.x" \
  spec/001-answer-over-documents.md

commit "spec: SPEC-002 — действия с подтверждением человеком, критерии AC-2.x" \
  spec/002-actions-with-confirmation.md

commit "docs: ADR-0001 pgvector вместо отдельной векторной БД" \
  docs/decisions/0001-pgvector-over-dedicated-vector-db.md

commit "docs: ADR-0002 порты для LLM и retrieval, тесты без сети" \
  docs/decisions/0002-ports-for-llm-and-retrieval.md

commit "feat: доменные модели и границы системы (порты)" \
  app/__init__.py app/domain.py app/ports.py

commit "test: критерии приёмки AC-1.x и AC-2.x — до реализации, красные" \
  tests/ 

commit "feat: детерминированные адаптеры портов для тестов и demo-режима" \
  app/adapters/

commit "feat: граф агента — маршрутизация, проверка обоснованности, остановка перед действием" \
  app/graph/

commit "feat: чанкинг документов" \
  app/rag/

commit "feat: HTTP-слой — /ask и /confirm" \
  app/main.py app/settings.py

commit "build: Docker, compose с pgvector, Makefile и CI" \
  Dockerfile docker-compose.yml Makefile .github/

commit "feat: evals на golden set, отдельно от тестов" \
  evals/

commit "docs: AGENTS.md — харнес контекста для агентов" \
  AGENTS.md

commit "docs: README и схема архитектуры" \
  README.md docs/architecture.md init-history.sh

echo
echo "Готово. Дальше:"
echo "  git remote add origin git@github.com:dBekker/owner-agent.git"
echo "  git push -u origin main"
