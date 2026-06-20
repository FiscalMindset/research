"""Per-token and aggregate analysis — basic to advanced.

Basic   : index, char/byte length, timing (dt, tokens/sec).
Mid     : token type (word/punct/space/number/code), is_boundary.
Advanced: running entropy of token distribution, repetition detection,
          burstiness, latency stability, vocabulary growth.

Designed to be cheap (no model calls) so it runs inline on every token.
"""
from __future__ import annotations

import math
import re
import time
from collections import Counter
from dataclasses import dataclass, field

_WORD = re.compile(r"^\s*[A-Za-z]+\W*$")
_NUM = re.compile(r"\d")
_PUNCT = re.compile(r"^[\s\W]+$")
_CODE_HINT = re.compile(r"[{}()\[\];=<>/\\|`]|def |class |import |return")


def classify(text: str) -> str:
    if text.strip() == "":
        return "space"
    if _CODE_HINT.search(text):
        return "code"
    if _NUM.search(text):
        return "number"
    if _PUNCT.match(text):
        return "punct"
    if _WORD.match(text):
        return "word"
    return "mixed"


@dataclass
class TokenAnalyzer:
    """Stateful analyzer for one generation stream (one span)."""

    span_id: str
    start_time: float = field(default_factory=time.perf_counter)
    last_time: float = field(default_factory=time.perf_counter)
    idx: int = 0
    total_chars: int = 0
    _counter: Counter = field(default_factory=Counter)
    _vocab: set[str] = field(default_factory=set)
    _dts: list[float] = field(default_factory=list)
    _texts: list[str] = field(default_factory=list)

    def analyze(self, text: str) -> dict:
        now = time.perf_counter()
        dt_ms = (now - self.last_time) * 1000.0
        elapsed_ms = (now - self.start_time) * 1000.0
        self.last_time = now
        self.idx += 1
        self.total_chars += len(text)
        self._counter[text] += 1
        self._vocab.add(text.strip().lower())
        self._dts.append(dt_ms)
        self._texts.append(text)

        # advanced: running Shannon entropy over seen tokens
        total = sum(self._counter.values())
        entropy = 0.0
        for c in self._counter.values():
            p = c / total
            entropy -= p * math.log2(p)

        # repetition: is this token a recent repeat?
        recent = self._texts[-6:-1]
        repeat = text in recent

        tokens_per_sec = (self.idx / (elapsed_ms / 1000.0)) if elapsed_ms > 0 else 0.0

        return {
            "idx": self.idx,
            "dt_ms": round(dt_ms, 2),
            "elapsed_ms": round(elapsed_ms, 2),
            "chars": len(text),
            "token_type": classify(text),
            "tokens_per_sec": round(tokens_per_sec, 2),
            "entropy": round(entropy, 3),
            "vocab_size": len(self._vocab),
            "repeat": repeat,
        }

    def summary(self) -> dict:
        """Aggregate stats for the whole stream (call at span end)."""
        if not self._dts:
            return {"count": 0}
        dts = self._dts[1:] or self._dts  # skip first (includes setup latency)
        mean = sum(dts) / len(dts)
        var = sum((d - mean) ** 2 for d in dts) / len(dts)
        std = math.sqrt(var)
        total_ms = (self.last_time - self.start_time) * 1000.0
        total = sum(self._counter.values())
        entropy = -sum((c / total) * math.log2(c / total) for c in self._counter.values())
        return {
            "count": self.idx,
            "total_chars": self.total_chars,
            "total_ms": round(total_ms, 1),
            "tokens_per_sec": round(self.idx / (total_ms / 1000.0), 2) if total_ms else 0,
            "mean_dt_ms": round(mean, 2),
            "std_dt_ms": round(std, 2),
            "burstiness": round(std / mean, 3) if mean else 0,  # >1 = bursty
            "vocab_size": len(self._vocab),
            "vocab_ratio": round(len(self._vocab) / self.idx, 3) if self.idx else 0,
            "entropy": round(entropy, 3),
            "type_distribution": dict(Counter(classify(t) for t in self._texts)),
        }
