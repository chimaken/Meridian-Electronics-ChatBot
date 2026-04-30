"""Application configuration from environment (no secrets in code)."""

from __future__ import annotations

from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        populate_by_name=True,
    )

    mcp_server_url: str = Field(..., validation_alias="MCP_SERVER_URL")

    openrouter_api_key: str = Field(..., validation_alias="OPENROUTER_API_KEY")
    openrouter_model: str = Field(
        default="google/gemini-2.0-flash-001",
        validation_alias="OPENROUTER_MODEL",
    )
    openrouter_base_url: str = Field(
        default="https://openrouter.ai/api/v1",
        validation_alias="OPENROUTER_BASE_URL",
    )
    openrouter_http_referer: str | None = Field(
        default=None,
        validation_alias="OPENROUTER_HTTP_REFERER",
    )
    openrouter_app_name: str | None = Field(
        default="Meridian Support Chatbot",
        validation_alias="OPENROUTER_APP_NAME",
    )
    openrouter_timeout_s: float = Field(
        default=180.0,
        validation_alias="OPENROUTER_TIMEOUT_S",
        description="HTTP timeout for OpenRouter chat completions (tool loops can be slow).",
    )
    openrouter_429_max_retries: int = Field(
        default=3,
        validation_alias="OPENROUTER_429_MAX_RETRIES",
        description="Extra attempts after HTTP 429 (exponential backoff). Set 0 to fail immediately.",
    )
    openrouter_429_base_delay_s: float = Field(
        default=1.5,
        validation_alias="OPENROUTER_429_BASE_DELAY_S",
        description="Base delay in seconds before retrying 429 (doubled each attempt).",
    )

    mcp_connect_timeout_s: float = Field(default=15.0, validation_alias="MCP_CONNECT_TIMEOUT_S")
    mcp_read_timeout_s: float = Field(default=120.0, validation_alias="MCP_READ_TIMEOUT_S")

    llm_temperature: float = Field(default=0.2, validation_alias="LLM_TEMPERATURE")
    agent_max_tool_rounds: int = Field(default=8, validation_alias="AGENT_MAX_TOOL_ROUNDS")

    feedback_log_path: str | None = Field(
        default=None,
        validation_alias="MERIDIAN_FEEDBACK_LOG",
        description="Optional path to append JSONL user feedback (also logged at INFO).",
    )


@lru_cache
def get_settings() -> Settings:
    return Settings()  # type: ignore[call-arg]
