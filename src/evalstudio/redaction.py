from __future__ import annotations

import re
from typing import Any

SENSITIVE_KEYS = {
    "api_key", "apikey", "authorization", "auth", "password", "secret", "token",
    "access_token", "refresh_token", "cookie", "set-cookie", "private_key",
}
PATTERNS = [
    (re.compile(r"\b(sk|ghp|gho|xox[baprs])[-_][A-Za-z0-9_-]{10,}\b"), "[REDACTED]"),
    (re.compile(r"(?i)\bbearer\s+[A-Za-z0-9._-]{10,}"), "Bearer [REDACTED]"),
    (re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b"), "[REDACTED_EMAIL]"),
]
REDACTED = "[REDACTED]"


def _redact_text(text: str) -> str:
    for pattern, replacement in PATTERNS:
        text = pattern.sub(replacement, text)
    return text


def redact(value: Any, key: str | None = None) -> Any:
    """Recursively redact sensitive keys and token/email patterns before storage."""
    if key and key.lower().replace("-", "_") in SENSITIVE_KEYS:
        return REDACTED
    if isinstance(value, dict):
        return {k: redact(v, k) for k, v in value.items()}
    if isinstance(value, list):
        return [redact(item) for item in value]
    if isinstance(value, str):
        return _redact_text(value)
    return value
