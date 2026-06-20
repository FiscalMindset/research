"""Central configuration. All env access lives here (see CONVENTIONS.md)."""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BACKEND_DIR / "data"
DATA_DIR.mkdir(exist_ok=True)


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(BACKEND_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # --- App ---
    app_name: str = "Aurora Research Engine"
    environment: str = "development"
    cors_origins: list[str] = Field(default_factory=lambda: ["http://localhost:3000"])

    # --- Database ---
    db_path: str = str(DATA_DIR / "aurora.db")

    # --- Ollama ---
    ollama_base_url: str = "http://localhost:11434"
    default_model: str = "llama3.2:3b"
    ollama_num_predict: int = 600       # cap output length so small models don't ramble
    ollama_keep_alive: str = "10m"      # keep model resident between pipeline calls

    # --- Groq (fast cloud inference, OpenAI-compatible) ---
    groq_api_key: str = ""
    groq_base_url: str = "https://api.groq.com/openai/v1"

    # --- CLI models ---
    claude_cli_path: str = "claude"
    claude_cli_enabled: bool = True
    opencode_cli_path: str = "opencode"
    opencode_cli_enabled: bool = True
    # default agent model is misconfigured on this machine; pin a known-good one.
    opencode_model: str = "opencode/deepseek-v4-flash-free"
    cli_timeout_seconds: int = 180

    # --- Langfuse (optional, self-hosted) ---
    langfuse_enabled: bool = False
    langfuse_host: str = "http://localhost:3001"
    langfuse_public_key: str = ""
    langfuse_secret_key: str = ""

    # --- Observability ---
    capture_tokens: bool = True

    # --- Security / Blindford exposure harness ---
    redact_secrets_in_storage: bool = True
    scan_enabled: bool = True
    github_api_url: str = "https://api.github.com"

    # --- Blindfold integration (the user's TDX-enclave key-protection solution) ---
    blindfold_proxy_url: str = "http://127.0.0.1:8787"
    blindfold_env_path: str = "/Volumes/algsoch/terminal 3/.env"
    blindfold_secret_env: str = "GROK_API_KEY"   # the protected credential to demo
    blindfold_sentinel: str = "__BLINDFOLD__"

    # email credential (for the agentic "use the sealed key" demo)
    smtp_email: str = ""
    smtp_password: str = ""
    blindfold_secret_env_email: str = "smtp_password"


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
