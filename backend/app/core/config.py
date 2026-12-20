from pathlib import Path
from typing import Annotated, List

from pydantic import field_validator, model_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict

ROOT_DIR = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(ROOT_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_env: str = "development"
    cors_origins: Annotated[List[str], NoDecode] = [
        "http://localhost:3000",
        "http://127.0.0.1:3000",
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ]

    # Database
    database_url: str = "postgresql+asyncpg://tradeflow:tradeflow_secret@localhost:5432/tradeflow_db"

    # LLM (Chat & Agent Tool Calling)
    llm_base_url: str = "https://api.deepseek.com/v1"
    llm_api_key: str = ""
    llm_model: str = "deepseek-chat"

    # Embedding (Decoupled from LLM)
    embedding_base_url: str = "https://api.siliconflow.cn/v1"
    embedding_api_key: str = ""
    embedding_model: str = "BAAI/bge-m3"
    embedding_dimensions: int = 1024

    # Cross-Encoder Reranker (Optional, falls back to RRF when unconfigured)
    rerank_base_url: str = "https://api.siliconflow.cn/v1/rerank"
    rerank_api_key: str = ""
    rerank_model: str = "BAAI/bge-reranker-v2-m3"

    # JWT Auth (Phase 5)
    jwt_secret_key: str = "tradeflow-dev-secret-change-in-production-min-32-bytes"
    jwt_algorithm: str = "HS256"
    jwt_expire_minutes: int = 10080

    # Public Demo Guardrails
    demo_analyze_rate_limit_per_hour: int = 20
    demo_byok_rate_limit_per_hour: int = 60

    @field_validator("cors_origins", mode="before")
    @classmethod
    def parse_cors_origins(cls, value: object) -> object:
        if isinstance(value, str):
            return [item.strip() for item in value.split(",") if item.strip()]
        return value

    @model_validator(mode="after")
    def reject_default_secret_in_prod(self) -> "Settings":
        default_secret = "tradeflow-dev-secret-change-in-production-min-32-bytes"
        if self.app_env.lower() == "production" and self.jwt_secret_key == default_secret:
            raise ValueError("Production requires a strong custom JWT_SECRET_KEY in .env")
        return self


settings = Settings()
