"""Small, reusable helper functions shared across the codebase."""

import base64
import re
from datetime import datetime
from typing import Any


def decode_base64url(data: str) -> str:
    """Decode Gmail API's base64url-encoded message body."""
    padded = data + "=" * (-len(data) % 4)
    return base64.urlsafe_b64decode(padded).decode("utf-8", errors="replace")


def strip_html(text: str) -> str:
    """Strip HTML tags from an email body for plain-text processing."""
    return re.sub(r"<[^>]+>", " ", text).strip()


def truncate(text: str, max_chars: int = 4000) -> str:
    """Truncate long email bodies before sending to the LLM to control token usage."""
    return text if len(text) <= max_chars else text[:max_chars] + "... [truncated]"


def safe_get(d: dict[str, Any], *keys: str, default: Any = None) -> Any:
    """Safely traverse nested dicts: safe_get(data, 'a', 'b', 'c')."""
    current = d
    for key in keys:
        if not isinstance(current, dict) or key not in current:
            return default
        current = current[key]
    return current


def to_iso(dt: datetime) -> str:
    return dt.isoformat()
