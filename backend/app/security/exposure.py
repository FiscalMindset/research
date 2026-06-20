"""Exposure detector — the Blindford instrumentation harness.

For every boundary-crossing piece of text it answers: did a secret cross here, which
secret, to where (local vs cloud), and how bad is it?

Sinks:
  chat_input    user typed/pasted something into the chat
  model_input   text about to be sent INTO a model (the critical cloud boundary)
  model_output  text a model produced
  tool_input    args sent to a tool (e.g. GitHub API)
  tool_output   data returned by a tool (e.g. repo file contents)
  persisted     text about to be written to the local DB

Location:
  local  stays on this machine (ollama, local db)
  cloud  leaves the machine (claude/opencode CLIs, github API)
"""
from __future__ import annotations

import structlog

from app.observability.events import bus
from app.observability.store import store
from app.security import scanner
from app.security.vault import vault

log = structlog.get_logger("aurora.exposure")

# which providers send data off-machine
_CLOUD_PROVIDERS = {"claude", "opencode", "github", "openai", "anthropic", "groq"}


def location_for(provider: str | None) -> str:
    if not provider:
        return "local"
    return "cloud" if provider in _CLOUD_PROVIDERS else "local"


def _severity(sink: str, location: str, managed: bool, intrinsic: str, expected: bool) -> str:
    """Final severity = function of where it went + how sensitive + whether it's expected use."""
    # The defining Blindford failure: a real (managed) secret reaching a cloud model.
    if sink == "model_input" and location == "cloud":
        return "critical"
    if sink == "model_output":
        return "critical" if managed else "high"
    if sink == "model_input" and location == "local":
        return "warning"  # left app code into a local model's context
    if sink == "tool_input" and location == "cloud":
        # expected: a github token going to github IS the intended use, but Blindford's
        # whole point is even this should be encrypted, so we surface it (lower if expected).
        return "info" if expected else ("critical" if managed else "high")
    if sink == "tool_output":
        return "high" if managed else "warning"
    if sink == "persisted":
        return "warning" if managed else "info"
    if sink == "chat_input":
        return "info"
    return "warning" if managed else "info"


def _context(text: str, value: str, width: int = 30) -> str:
    i = text.find(value)
    if i < 0:
        return ""
    start = max(0, i - width)
    end = min(len(text), i + len(value) + width)
    snippet = text[start:end].replace(value, scanner.mask(value))
    return ("…" if start > 0 else "") + snippet + ("…" if end < len(text) else "")


async def inspect(
    text: str,
    sink: str,
    provider: str | None = None,
    trace_id: str | None = None,
    span_id: str | None = None,
    expected: bool = False,
) -> list[dict]:
    """Scan `text` at a boundary; record + emit exposures. Returns the exposure dicts."""
    if not text:
        return []

    location = location_for(provider)
    exposures: list[dict] = []
    seen_values: set[str] = set()

    # 1) managed-secret literal matches (definitive leak of a vaulted credential)
    for m in vault.match(text):
        val = vault.get_item(item_id=m["vault_id"])
        v = val["value"] if val else ""
        seen_values.add(v)
        sev = _severity(sink, location, managed=True, intrinsic="critical", expected=expected)
        exp = {
            "trace_id": trace_id, "span_id": span_id, "sink": sink, "provider": provider or "n/a",
            "location": location, "severity": sev, "kind": "vault_match",
            "masked": m["masked"], "fingerprint": m["fingerprint"], "vault_id": m["vault_id"],
            "context": _context(text, v) if v else "",
            "name": m["name"], "expected": expected,
        }
        exposures.append(exp)

    # 2) pattern / entropy findings (any credential-looking string)
    for f in scanner.scan(text):
        if f.value in seen_values:
            continue
        sev = _severity(sink, location, managed=False, intrinsic=f.severity, expected=expected)
        exp = {
            "trace_id": trace_id, "span_id": span_id, "sink": sink, "provider": provider or "n/a",
            "location": location, "severity": sev, "kind": f.kind,
            "masked": f.masked, "fingerprint": None, "vault_id": None,
            "context": _context(text, f.value), "name": None, "expected": expected,
        }
        exposures.append(exp)

    # persist + emit
    for exp in exposures:
        await store.add_exposure(exp)
        await bus.publish({"type": "exposure", **exp}, topic=trace_id or "global")
        log.warning("exposure_detected", sink=sink, provider=provider, location=location,
                    severity=exp["severity"], kind=exp["kind"], masked=exp["masked"])

    return exposures


async def guard_persist(text: str) -> str:
    """Scan + redact text before it's written to the local DB (defense in depth)."""
    from app.config import settings
    if not getattr(settings, "redact_secrets_in_storage", True):
        return text
    findings = scanner.scan(text)
    return scanner.redact(text, findings) if findings else text
