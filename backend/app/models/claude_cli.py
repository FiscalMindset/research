"""Claude Max via the `claude` CLI (print mode, no API key).

Native streaming uses `--output-format stream-json --include-partial-messages --verbose`
and parses `content_block_delta` text deltas in real time.
"""
from __future__ import annotations

import json

from app.config import settings
from app.models.cli_base import CLIChatModel


class ClaudeCLIChatModel(CLIChatModel):
    supports_native_stream: bool = True

    def _build_argv(self, prompt: str) -> list[str]:
        # non-streaming sync path
        return [self.cli_path, "-p", "--output-format", "text", *self.extra_args]

    def _build_stream_argv(self, prompt: str) -> list[str]:
        return [
            self.cli_path, "-p",
            "--output-format", "stream-json",
            "--include-partial-messages",
            "--verbose",
            *self.extra_args,
        ]

    def _use_stdin(self) -> bool:
        return True

    def _extract_delta(self, line: str) -> str | None:
        line = line.strip()
        if not line or not line.startswith("{"):
            return None
        try:
            obj = json.loads(line)
        except json.JSONDecodeError:
            return None
        if obj.get("type") == "stream_event":
            ev = obj.get("event", {})
            if ev.get("type") == "content_block_delta":
                delta = ev.get("delta", {})
                if delta.get("type") == "text_delta":
                    return delta.get("text")
        return None

    def _extract_meta(self, line: str) -> dict | None:
        line = line.strip()
        if not line.startswith("{") or '"result"' not in line:
            return None
        try:
            obj = json.loads(line)
        except json.JSONDecodeError:
            return None
        if obj.get("type") != "result":
            return None
        usage = obj.get("usage", {}) or {}
        return {
            "provider": "claude",
            "cost_usd": obj.get("total_cost_usd"),
            "duration_ms": obj.get("duration_ms"),
            "input_tokens": usage.get("input_tokens"),
            "output_tokens": usage.get("output_tokens"),
            "cache_read_tokens": usage.get("cache_read_input_tokens"),
        }


def make_claude(model_label: str = "claude-max") -> ClaudeCLIChatModel:
    return ClaudeCLIChatModel(
        cli_path=settings.claude_cli_path,
        provider="claude",
        model_label=model_label,
        timeout=settings.cli_timeout_seconds,
    )
