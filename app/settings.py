from __future__ import annotations

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_prefix="OWNER_AGENT_", extra="ignore")

    # demo — детерминированные адаптеры, без сети и БД (по умолчанию).
    # live — OpenAI + pgvector.
    mode: str = "demo"

    database_url: str = "postgresql://owner:owner@localhost:5432/owner_agent"
    openai_api_key: str = ""
    openai_model: str = "gpt-4o-mini"
    tenant_id: str = "demo"
    retrieval_limit: int = 5
