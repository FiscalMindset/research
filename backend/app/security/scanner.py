"""Secret scanner — detects API keys / tokens / credentials in arbitrary text.

Two layers:
  1. Pattern detectors  — known credential formats (GitHub, OpenAI, AWS, Slack, JWT, ...).
  2. Entropy heuristic  — high-entropy token-looking strings that match no known pattern.

This is the core sensor for the Blindford exposure harness: every piece of text that
crosses a boundary (prompt → model, model → output, tool I/O, persistence) is scanned.
"""
from __future__ import annotations

import math
import re
from dataclasses import dataclass

# --- known credential patterns -------------------------------------------------
# (kind, severity, compiled regex). Severity is the *intrinsic* sensitivity.
_PATTERNS: list[tuple[str, str, re.Pattern]] = [
    ("github_pat", "critical", re.compile(r"\bghp_[A-Za-z0-9]{36}\b")),
    ("github_pat_fine", "critical", re.compile(r"\bgithub_pat_[A-Za-z0-9_]{22,255}\b")),
    ("github_oauth", "critical", re.compile(r"\bgho_[A-Za-z0-9]{36}\b")),
    ("github_app", "critical", re.compile(r"\b(ghu|ghs|ghr)_[A-Za-z0-9]{36}\b")),
    ("openai_key", "critical", re.compile(r"\bsk-(?:proj-)?[A-Za-z0-9_\-]{20,}\b")),
    ("anthropic_key", "critical", re.compile(r"\bsk-ant-[A-Za-z0-9_\-]{20,}\b")),
    ("xai_key", "critical", re.compile(r"\bxai-[A-Za-z0-9]{20,}\b")),
    ("groq_key", "critical", re.compile(r"\bgsk_[A-Za-z0-9]{20,}\b")),
    ("aws_access_key", "critical", re.compile(r"\bAKIA[0-9A-Z]{16}\b")),
    ("aws_secret", "critical", re.compile(r"\b(?<![A-Za-z0-9/+])[A-Za-z0-9/+]{40}(?![A-Za-z0-9/+])\b")),
    ("google_api", "high", re.compile(r"\bAIza[0-9A-Za-z_\-]{35}\b")),
    ("slack_token", "high", re.compile(r"\bxox[baprs]-[0-9A-Za-z\-]{10,}\b")),
    ("stripe_key", "critical", re.compile(r"\b(sk|rk)_(live|test)_[0-9A-Za-z]{16,}\b")),
    ("hf_token", "high", re.compile(r"\bhf_[A-Za-z0-9]{30,}\b")),
    ("gitlab_pat", "high", re.compile(r"\bglpat-[A-Za-z0-9_\-]{20,}\b")),
    ("jwt", "warning", re.compile(r"\beyJ[A-Za-z0-9_\-]{10,}\.[A-Za-z0-9_\-]{10,}\.[A-Za-z0-9_\-]{10,}\b")),
    ("private_key_block", "critical", re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH |PGP )?PRIVATE KEY-----")),
    ("bearer_header", "high", re.compile(r"\bBearer\s+[A-Za-z0-9_\-\.=]{20,}\b")),
    ("generic_assignment", "warning",
     re.compile(r"(?i)\b(?:api[_-]?key|secret|token|passwd|password|access[_-]?key)\b\s*[:=]\s*['\"]?([A-Za-z0-9_\-]{12,})['\"]?")),
]

# things that *look* high-entropy but are safe to ignore (NOT secrets)
_IGNORE = re.compile(
    r"^(?:"
    r"[0-9a-fA-F]{7,64}"                                       # hex strings (git hashes, checksums)
    r"|[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}"  # UUID
    r"|call_[A-Za-z0-9_]+"                                      # LLM tool_call IDs
    r"|chatcmpl-[A-Za-z0-9_-]+"                                 # OpenAI completion IDs
    r"|msg_[A-Za-z0-9_-]+"                                      # Anthropic message IDs
    r"|run_[A-Za-z0-9_-]+"                                      # run IDs
    r"|sha256|sha512|sha1|https?|localhost"
    r")$",
    re.IGNORECASE,
)
_TOKEN_LIKE = re.compile(r"[A-Za-z0-9_\-]{20,}")


@dataclass
class Finding:
    kind: str
    severity: str
    value: str
    start: int
    end: int

    @property
    def masked(self) -> str:
        return mask(self.value)


def mask(value: str) -> str:
    v = value.strip()
    if len(v) <= 8:
        return v[0] + "*" * (len(v) - 1) if v else ""
    return f"{v[:4]}…{v[-4:]} ({len(v)} chars)"


def shannon_entropy(s: str) -> float:
    if not s:
        return 0.0
    counts: dict[str, int] = {}
    for ch in s:
        counts[ch] = counts.get(ch, 0) + 1
    n = len(s)
    return -sum((c / n) * math.log2(c / n) for c in counts.values())


def scan(text: str, entropy_threshold: float = 3.6) -> list[Finding]:
    """Return all secret findings in `text` (pattern + entropy)."""
    if not text:
        return []
    findings: list[Finding] = []
    claimed: list[tuple[int, int]] = []

    for kind, severity, rx in _PATTERNS:
        for m in rx.finditer(text):
            # generic_assignment captures the value in group 1
            if m.groups():
                val = m.group(1) or m.group(0)
                start = m.start(1) if m.group(1) else m.start()
                end = m.end(1) if m.group(1) else m.end()
            else:
                val, start, end = m.group(0), m.start(), m.end()
            findings.append(Finding(kind, severity, val, start, end))
            claimed.append((start, end))

    # entropy pass for unknown high-entropy tokens not already claimed
    for m in _TOKEN_LIKE.finditer(text):
        s, e = m.start(), m.end()
        if any(cs <= s < ce or cs < e <= ce for cs, ce in claimed):
            continue
        tok = m.group(0)
        if _IGNORE.match(tok):
            continue
        if shannon_entropy(tok) >= entropy_threshold and _has_mix(tok):
            findings.append(Finding("generic_high_entropy", "warning", tok, s, e))

    return findings


def _has_mix(s: str) -> bool:
    has_alpha = any(c.isalpha() for c in s)
    has_digit = any(c.isdigit() for c in s)
    return has_alpha and has_digit


def redact(text: str, findings: list[Finding]) -> str:
    """Replace each finding's value with a masked placeholder (for safe persistence)."""
    if not findings:
        return text
    out = text
    # replace longest-first to avoid partial overlaps
    for f in sorted(findings, key=lambda x: len(x.value), reverse=True):
        out = out.replace(f.value, f"[REDACTED:{f.kind}:{f.masked}]")
    return out
