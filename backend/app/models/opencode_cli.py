"""OpenCode via the `opencode run` CLI."""
from __future__ import annotations

from app.config import settings
from app.models.cli_base import CLIChatModel


class OpenCodeCLIChatModel(CLIChatModel):
    """Drives `opencode run <message>`; prompt passed as positional arg."""

    def _build_argv(self, prompt: str) -> list[str]:
        argv = [self.cli_path, "run"]
        if self.model_label and self.model_label != "opencode":
            argv += ["--model", self.model_label]
        argv += [*self.extra_args, prompt]
        return argv

    def _use_stdin(self) -> bool:
        return False


def make_opencode(model_label: str = "opencode") -> OpenCodeCLIChatModel:
    return OpenCodeCLIChatModel(
        cli_path=settings.opencode_cli_path,
        provider="opencode",
        model_label=model_label,
        timeout=settings.cli_timeout_seconds,
    )
