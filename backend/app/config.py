from functools import lru_cache
from typing import Self

from pydantic import Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(".env", "../.env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    database_url: str = Field(alias="DATABASE_URL")
    supabase_db_url: str | None = Field(default=None, alias="SUPABASE_DB_URL")

    jwt_secret: str = Field(alias="JWT_SECRET")
    jwt_expires_minutes: int = Field(default=15, alias="JWT_EXPIRES_MINUTES")
    jwt_refresh_expires_minutes: int = Field(default=10080, alias="JWT_REFRESH_EXPIRES_MINUTES")

    order_webhook_secret: str = Field(default="change-me", alias="ORDER_WEBHOOK_SECRET")
    internal_token: str = Field(default="change-me", alias="INTERNAL_TOKEN")
    n8n_base_url: str = Field(default="http://localhost:5678", alias="N8N_BASE_URL")
    n8n_inbound_token: str = Field(default="change-me", alias="N8N_INBOUND_TOKEN")
    whatsapp_enabled: bool = Field(default=False, alias="WHATSAPP_ENABLED")

    checkin_wait_minutes: int = Field(default=30, alias="CHECKIN_WAIT_MINUTES")
    no_reply_timeout_minutes: int = Field(default=60, alias="NO_REPLY_TIMEOUT_MINUTES")
    ambulance_arrival_sim_seconds: int = Field(default=10, alias="AMBULANCE_ARRIVAL_SIM_SECONDS")

    embedding_provider: str = Field(default="gemini", alias="EMBEDDING_PROVIDER")
    chat_provider: str = Field(default="gemini", alias="CHAT_PROVIDER")
    gemini_api_key: str | None = Field(default=None, alias="GEMINI_API_KEY")
    gemini_chat_model: str = Field(default="gemini-2.0-flash", alias="GEMINI_CHAT_MODEL")
    gemini_embed_model: str = Field(default="text-embedding-004", alias="GEMINI_EMBED_MODEL")

    embeddings_provider: str | None = Field(default=None, alias="EMBEDDINGS_PROVIDER")
    embeddings_base_url: str = Field(default="http://localhost:11434", alias="EMBEDDINGS_BASE_URL")
    embeddings_model: str = Field(default="nomic-embed-text", alias="EMBEDDINGS_MODEL")
    embeddings_dim: int = Field(default=768, alias="EMBEDDINGS_DIM")

    cors_origins: str = Field(default="http://localhost:3000", alias="CORS_ORIGINS")

    log_format: str = Field(default="text", alias="LOG_FORMAT")
    log_level: str = Field(default="INFO", alias="LOG_LEVEL")

    summary_model: str | None = Field(default=None, alias="SUMMARY_MODEL")
    demo_wallet_start_paise: int = Field(default=100000, alias="DEMO_WALLET_START_PAISE")
    demo_customer_phone: str | None = Field(default=None, alias="DEMO_CUSTOMER_PHONE")
    demo_seed_password: str = Field(default="demo-password", alias="DEMO_SEED_PASSWORD")

    @model_validator(mode="after")
    def _legacy_embedding_provider(self) -> Self:
        if self.embeddings_provider:
            object.__setattr__(self, "embedding_provider", self.embeddings_provider)
        return self

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()