"""Прод-реализация Retriever поверх PostgreSQL + pgvector.

Почему pgvector, а не отдельная векторная БД — docs/decisions/0001.

Зависимости (psycopg, openai) импортируются лениво: тесты и CI не должны
требовать драйвер БД и ключ, чтобы проверить логику графа.
"""

from __future__ import annotations

from collections.abc import Sequence

from app.domain import Chunk
from app.ports import RetrievalError

SEARCH_SQL = """
SELECT doc_id, title, text, 1 - (embedding <=> %(q)s::vector) AS score
FROM   chunks
WHERE  tenant_id = %(tenant)s
ORDER  BY embedding <=> %(q)s::vector
LIMIT  %(limit)s
"""


class PgVectorRetriever:
    def __init__(self, dsn: str, embedder, *, tenant_id: str, timeout_s: float = 3.0):
        self._dsn = dsn
        self._embedder = embedder
        self._tenant_id = tenant_id
        self._timeout_s = timeout_s

    def search(self, query: str, *, limit: int = 5) -> Sequence[Chunk]:
        try:
            import psycopg  # локальный импорт: см. docstring модуля

            vector = self._embedder.embed(query)
            with (
                psycopg.connect(self._dsn, connect_timeout=self._timeout_s) as conn,
                conn.cursor() as cur,
            ):
                cur.execute(SEARCH_SQL, {"q": vector, "tenant": self._tenant_id, "limit": limit})
                rows = cur.fetchall()
        except Exception as exc:  # noqa: BLE001 — наружу отдаём один тип отказа
            # Наружу всегда RetrievalError: узел графа обязан отличать
            # «поиск сломался» от «ничего не нашлось». Это разные ответы
            # пользователю (AC-1.2 против AC-1.4).
            raise RetrievalError(str(exc)) from exc

        return [Chunk(doc_id=r[0], title=r[1], text=r[2], score=float(r[3])) for r in rows]
