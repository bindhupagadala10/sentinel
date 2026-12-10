"""LangSmith helpers. Tracing is opt-in (LANGSMITH_TRACING=true + LANGSMITH_API_KEY).
Only synthetic data should ever be traced."""

from __future__ import annotations

import os


def enabled() -> bool:
    return os.getenv("LANGSMITH_TRACING", "").lower() == "true" and bool(os.getenv("LANGSMITH_API_KEY"))
