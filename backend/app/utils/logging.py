from __future__ import annotations

import logging
import re

SENSITIVE_PATTERN = re.compile(
    r"(?i)(password|passwd|secret|token|authorization|cookie|csrf|api[_-]?key)\s*[:=]\s*[^\s,;\"']+"
)


class RedactingFilter(logging.Filter):
    """Scrub secret-like key/value pairs from formatted log messages."""

    def filter(self, record: logging.LogRecord) -> bool:
        try:
            message = record.getMessage()
            redacted = SENSITIVE_PATTERN.sub(r"\1=[REDACTED]", message)
            if redacted != message:
                record.msg = redacted
                record.args = ()
        except Exception:
            pass
        return True


def configure_logging(level: str = "INFO") -> None:
    """Configure structured application logging with secret redaction."""
    root_logger = logging.getLogger()
    root_logger.setLevel(getattr(logging, level.upper(), logging.INFO))

    if not root_logger.handlers:
        handler = logging.StreamHandler()
        formatter = logging.Formatter(
            "%(asctime)s | %(levelname)s | %(name)s | %(message)s"
        )
        handler.setFormatter(formatter)
        root_logger.addHandler(handler)

    for handler in root_logger.handlers:
        if not any(isinstance(f, RedactingFilter) for f in handler.filters):
            handler.addFilter(RedactingFilter())
