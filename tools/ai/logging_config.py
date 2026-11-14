from __future__ import annotations
import logging
import re
import sys
from typing import Any, Set

SECRET_PATTERNS = [
    (re.compile(r'(sk-or-v1-[a-zA-Z0-9_-]{20,})'), '[OPENROUTER_KEY]'),
    (re.compile(r'(AIza[0-9A-Za-z_-]{30,})'), '[GEMINI_KEY]'),
    (re.compile(r'(x-goog-api-key["\']?\s*[:=]\s*["\']?)[^"\'\s,}]+'), r'\1[GEMINI_KEY]'),
    (re.compile(r'(Authorization:\s*Bearer\s+)[^\s]+'), r'\1[REDACTED]'),
]

PII_PATTERNS = [
    (re.compile(r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b'), '[EMAIL]'),
    (re.compile(r'\b(?:\+?\d{1,3}[-.\s]?)?\(?\d{3}\)?[-.\s]?\d{3}[-.\s]?\d{4}\b'), '[PHONE]'),
    (re.compile(r'\b\d{4}[-\s]?\d{4}[-\s]?\d{4}[-\s]?\d{4}\b'), '[CARD]'),
]

SENSITIVE_FIELDS = frozenset({
    "api_key", "authorization", "password", "token", "secret",
    "email", "phone", "address", "ssn", "credit_card"
})

class RedactingFilter(logging.Filter):
    def __init__(self):
        super().__init__()
        self._all_patterns = SECRET_PATTERNS + PII_PATTERNS

    def filter(self, record: logging.LogRecord) -> bool:
        if isinstance(record.msg, str):
            record.msg = self._redact(record.msg)
        if record.args:
            record.args = tuple(self._redact_arg(a) for a in record.args)
        return True

    def _redact(self, value: str) -> str:
        for pattern, repl in self._all_patterns:
            value = pattern.sub(repl, value)
        return value

    def _redact_arg(self, value: Any) -> Any:
        if isinstance(value, str):
            return self._redact(value)
        if isinstance(value, dict):
            return {k: "[REDACTED]" if k.lower() in SENSITIVE_FIELDS else self._redact_arg(v)
                    for k, v in value.items()}
        if isinstance(value, (list, tuple)):
            return type(value)(self._redact_arg(v) for v in value)
        return value

def setup_logging(level: str = "INFO") -> None:
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(logging.Formatter(
        "%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S"
    ))
    handler.addFilter(RedactingFilter())

    root = logging.getLogger()
    root.setLevel(level)
    root.handlers = [handler]

    logging.getLogger("httpx").setLevel(logging.WARNING)
    logging.getLogger("httpcore").setLevel(logging.WARNING)