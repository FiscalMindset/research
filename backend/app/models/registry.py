"""Model registry — single source of truth mapping a model id -> LangChain chat model.

Model id format: "<provider>:<name>"
  ollama:llama3.2:3b   ollama:phi3:latest   claude:claude-max   opencode:opencode
"""
from __future__ import annotations

import httpx
import structlog
from langchain_core.language_models import BaseChatModel
from langchain_groq import ChatGroq
from langchain_ollama import ChatOllama

from app.config import settings
from app.models.claude_cli import make_claude
from app.models.opencode_cli import make_opencode

log = structlog.get_logger("aurora.registry")


class ModelInfo(dict):
    pass


class ModelRegistry:
    def __init__(self) -> None:
        self._cache: dict[str, BaseChatModel] = {}
        self._catalog: list[dict] = []

    async def refresh(self) -> list[dict]:
        """Rebuild the catalog: live Ollama models + configured CLI models."""
        catalog: list[dict] = []

        # Ollama (discover live)
        try:
            async with httpx.AsyncClient(timeout=12) as client:
                resp = await client.get(f"{settings.ollama_base_url}/api/tags")
                resp.raise_for_status()
                for m in resp.json().get("models", []):
                    name = m.get("name")
                    catalog.append({
                        "id": f"ollama:{name}",
                        "provider": "ollama",
                        "name": name,
                        "transport": "http",
                        "size": m.get("size"),
                        "available": True,
                    })
        except Exception as exc:  # noqa: BLE001
            log.warning("ollama_discovery_failed", error=str(exc))

        # Groq (discover chat models via OpenAI-compatible endpoint)
        if settings.groq_api_key:
            try:
                async with httpx.AsyncClient(timeout=10) as client:
                    resp = await client.get(
                        f"{settings.groq_base_url}/models",
                        headers={"Authorization": f"Bearer {settings.groq_api_key}"},
                    )
                    resp.raise_for_status()
                    _skip = ("whisper", "tts", "guard", "embed", "prompt-guard", "orpheus")
                    for m in resp.json().get("data", []):
                        mid = m.get("id", "")
                        if not mid or any(s in mid.lower() for s in _skip):
                            continue
                        catalog.append({
                            "id": f"groq:{mid}", "provider": "groq", "name": f"Groq · {mid}",
                            "transport": "http", "available": True,
                        })
            except Exception as exc:  # noqa: BLE001
                log.warning("groq_discovery_failed", error=str(exc))

        # CLI models (configured)
        if settings.claude_cli_enabled:
            catalog.append({
                "id": "claude:claude-max", "provider": "claude", "name": "Claude Max (CLI)",
                "transport": "cli", "available": True,
            })
        if settings.opencode_cli_enabled:
            catalog.append({
                "id": f"opencode:{settings.opencode_model}", "provider": "opencode",
                "name": f"OpenCode · {settings.opencode_model.split('/')[-1]} (CLI)",
                "transport": "cli", "available": True,
            })

        self._catalog = catalog
        return catalog

    def catalog(self) -> list[dict]:
        return self._catalog

    def get(self, model_id: str, num_predict: int | None = None) -> BaseChatModel:
        # cache key includes the output cap so intermediate steps can use shorter limits
        cache_key = f"{model_id}#{num_predict}" if num_predict else model_id
        if cache_key in self._cache:
            return self._cache[cache_key]

        provider, _, name = model_id.partition(":")
        if provider == "ollama":
            model = ChatOllama(
                model=name,
                base_url=settings.ollama_base_url,
                # speed: cap output length, keep the model resident between pipeline calls
                num_predict=num_predict or settings.ollama_num_predict,
                keep_alive=settings.ollama_keep_alive,
                temperature=0.7,
            )
        elif provider == "groq":
            model = ChatGroq(
                model=name,
                api_key=settings.groq_api_key,
                temperature=0.7,
                max_tokens=num_predict or settings.ollama_num_predict,
            )
        elif provider == "claude":
            model = make_claude(name or "claude-max")
        elif provider == "opencode":
            model = make_opencode(name or "opencode")
        else:
            raise ValueError(f"Unknown provider in model id: {model_id!r}")

        self._cache[cache_key] = model
        return model

    def default_id(self) -> str:
        # prefer a fast Groq model when available, else local Ollama default
        ids = {m["id"] for m in self._catalog}
        for pref in ("groq:llama-3.3-70b-versatile", "groq:llama-3.1-8b-instant"):
            if pref in ids:
                return pref
        return f"ollama:{settings.default_model}"


registry = ModelRegistry()
