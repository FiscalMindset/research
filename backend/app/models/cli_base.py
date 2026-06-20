"""Base LangChain chat model that wraps a CLI tool (Claude Max, OpenCode).

These tools have no API key — we drive them via subprocess. The adapter conforms
to LangChain's BaseChatModel so LangGraph can route to them like any model.

Phase 1: non-streaming subprocess call, then we re-emit the output as word chunks
so the observability/token layer still sees a stream. Phase 2 will switch to the
tools' native streaming JSON output.
"""
from __future__ import annotations

import asyncio
import re
from collections.abc import AsyncIterator, Iterator
from contextvars import ContextVar
from typing import Any

import structlog
from langchain_core.callbacks import (
    AsyncCallbackManagerForLLMRun,
    CallbackManagerForLLMRun,
)
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessage, AIMessageChunk, BaseMessage
from langchain_core.outputs import ChatGeneration, ChatGenerationChunk, ChatResult

from app.config import settings

log = structlog.get_logger("aurora.cli_model")

_CHUNK = re.compile(r"(\s+|\S+)")

# usage/cost reported by a CLI model's final result line, read by stream_call after a stream.
cli_usage: ContextVar[dict | None] = ContextVar("cli_usage", default=None)


def messages_to_prompt(messages: list[BaseMessage]) -> str:
    parts: list[str] = []
    for m in messages:
        role = getattr(m, "type", "user")
        prefix = {"system": "System", "human": "User", "ai": "Assistant"}.get(role, role.title())
        parts.append(f"{prefix}: {m.content}")
    parts.append("Assistant:")
    return "\n\n".join(parts)


class CLIChatModel(BaseChatModel):
    """Generic CLI-backed chat model."""

    cli_path: str
    provider: str
    model_label: str
    extra_args: list[str] = []
    timeout: int = settings.cli_timeout_seconds
    supports_native_stream: bool = False

    @property
    def _llm_type(self) -> str:
        return f"cli::{self.provider}"

    @property
    def _identifying_params(self) -> dict[str, Any]:
        return {"provider": self.provider, "model": self.model_label}

    def _build_argv(self, prompt: str) -> list[str]:
        """Override per-tool. Default expects: <cli> <extra_args...> <prompt-via-stdin>."""
        return [self.cli_path, *self.extra_args]

    def _build_stream_argv(self, prompt: str) -> list[str]:
        """Override for native streaming. Default falls back to non-stream argv."""
        return self._build_argv(prompt)

    def _extract_delta(self, line: str) -> str | None:
        """Override: parse one stdout line of stream output, return text delta or None."""
        return None

    def _extract_meta(self, line: str) -> dict | None:
        """Override: parse a stdout line for usage/cost metadata, return dict or None."""
        return None

    def _use_stdin(self) -> bool:
        return True

    # --- sync path ---
    def _generate(
        self,
        messages: list[BaseMessage],
        stop: list[str] | None = None,
        run_manager: CallbackManagerForLLMRun | None = None,
        **kwargs: Any,
    ) -> ChatResult:
        text = asyncio.run(self._run(messages_to_prompt(messages)))
        msg = AIMessage(content=text, response_metadata=self._meta())
        return ChatResult(generations=[ChatGeneration(message=msg)])

    # --- async path ---
    async def _agenerate(
        self,
        messages: list[BaseMessage],
        stop: list[str] | None = None,
        run_manager: AsyncCallbackManagerForLLMRun | None = None,
        **kwargs: Any,
    ) -> ChatResult:
        text = await self._run(messages_to_prompt(messages))
        msg = AIMessage(content=text, response_metadata=self._meta())
        return ChatResult(generations=[ChatGeneration(message=msg)])

    async def _astream(
        self,
        messages: list[BaseMessage],
        stop: list[str] | None = None,
        run_manager: AsyncCallbackManagerForLLMRun | None = None,
        **kwargs: Any,
    ) -> AsyncIterator[ChatGenerationChunk]:
        prompt = messages_to_prompt(messages)
        if self.supports_native_stream:
            async for chunk in self._native_stream(prompt):
                yield chunk
            return
        # fallback: run once, then re-chunk into words for a stream feel
        text = await self._run(prompt)
        for piece in _CHUNK.findall(text):
            if not piece:
                continue
            await asyncio.sleep(0)
            yield ChatGenerationChunk(message=AIMessageChunk(content=piece))

    async def _native_stream(self, prompt: str) -> AsyncIterator[ChatGenerationChunk]:
        argv = self._build_stream_argv(prompt)
        try:
            proc = await asyncio.create_subprocess_exec(
                *argv,
                stdin=asyncio.subprocess.PIPE if self._use_stdin() else None,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )
        except FileNotFoundError:
            yield ChatGenerationChunk(
                message=AIMessageChunk(content=f"[{self.provider} CLI not found at '{self.cli_path}']")
            )
            return

        if self._use_stdin() and proc.stdin is not None:
            proc.stdin.write(prompt.encode())
            await proc.stdin.drain()
            proc.stdin.close()

        assert proc.stdout is not None
        got_any = False
        try:
            while True:
                line = await asyncio.wait_for(proc.stdout.readline(), timeout=self.timeout)
                if not line:
                    break
                decoded = line.decode(errors="replace")
                delta = self._extract_delta(decoded)
                if delta:
                    got_any = True
                    yield ChatGenerationChunk(message=AIMessageChunk(content=delta))
                else:
                    meta = self._extract_meta(decoded)
                    if meta:
                        cli_usage.set(meta)
        except asyncio.TimeoutError:
            yield ChatGenerationChunk(
                message=AIMessageChunk(content=f"\n[{self.provider} stream timed out]")
            )
        finally:
            try:
                await asyncio.wait_for(proc.wait(), timeout=5)
            except (asyncio.TimeoutError, ProcessLookupError):
                try:
                    proc.kill()
                except ProcessLookupError:
                    pass
        if not got_any:
            err = (await proc.stderr.read()).decode(errors="replace").strip() if proc.stderr else ""
            if err:
                yield ChatGenerationChunk(message=AIMessageChunk(content=f"[{self.provider}] {err[:300]}"))

    def _stream(
        self,
        messages: list[BaseMessage],
        stop: list[str] | None = None,
        run_manager: CallbackManagerForLLMRun | None = None,
        **kwargs: Any,
    ) -> Iterator[ChatGenerationChunk]:
        text = asyncio.run(self._run(messages_to_prompt(messages)))
        for piece in _CHUNK.findall(text):
            if piece:
                yield ChatGenerationChunk(message=AIMessageChunk(content=piece))

    def _meta(self) -> dict[str, Any]:
        return {"provider": self.provider, "model": self.model_label, "transport": "cli"}

    async def _run(self, prompt: str) -> str:
        argv = self._build_argv(prompt)
        try:
            if self._use_stdin():
                proc = await asyncio.create_subprocess_exec(
                    *argv,
                    stdin=asyncio.subprocess.PIPE,
                    stdout=asyncio.subprocess.PIPE,
                    stderr=asyncio.subprocess.PIPE,
                )
                out, err = await asyncio.wait_for(
                    proc.communicate(prompt.encode()), timeout=self.timeout
                )
            else:
                proc = await asyncio.create_subprocess_exec(
                    *argv,
                    stdout=asyncio.subprocess.PIPE,
                    stderr=asyncio.subprocess.PIPE,
                )
                out, err = await asyncio.wait_for(proc.communicate(), timeout=self.timeout)
        except asyncio.TimeoutError:
            return f"[{self.provider} timed out after {self.timeout}s]"
        except FileNotFoundError:
            return f"[{self.provider} CLI not found at '{self.cli_path}']"

        text = (out or b"").decode(errors="replace").strip()
        if proc.returncode != 0 and not text:
            return f"[{self.provider} error] {(err or b'').decode(errors='replace').strip()}"
        return text
