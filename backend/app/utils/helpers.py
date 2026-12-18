"""Shared utility functions for ObjectIds, slugs, dates, and safe MongoDB regex."""

import re
import unicodedata
from datetime import datetime, timezone
from typing import Any

from bson import ObjectId
from bson.errors import InvalidId

from app.core.exceptions import ValidationError


def to_object_id(value: str, field_name: str = "id") -> ObjectId:
    """Safely parse a string into a BSON ObjectId."""
    try:
        return ObjectId(value)
    except (InvalidId, TypeError) as exc:
        raise ValidationError(f"Invalid {field_name} format") from exc


def oid_str(value: Any) -> str | None:
    if value is None:
        return None
    return str(value)


def slugify(text: str, max_length: int = 48) -> str:
    """Convert arbitrary text into a URL-safe lowercase slug."""
    normalized = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode("ascii")
    slug = re.sub(r"[^a-zA-Z0-9]+", "-", normalized).strip("-").lower()
    slug = re.sub(r"-{2,}", "-", slug)
    return slug[:max_length].strip("-") or "workspace"


def make_project_key(name: str, fallback: str = "PRJ") -> str:
    """Generate a compact uppercase project key (2-6 chars) from a project name."""
    words = re.findall(r"[A-Za-z0-9]+", name)
    if not words:
        return fallback
    if len(words) == 1:
        key = words[0][:4].upper()
    else:
        key = "".join(word[0] for word in words[:4]).upper()
    return key if len(key) >= 2 else (key + "X")


def escape_regex(query: str) -> str:
    """Escape regex metacharacters to prevent ReDoS / NoSQL regex injection."""
    return re.escape(query.strip())


def serialize_dt(value: datetime | None) -> str | None:
    if value is None:
        return None
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    return value.isoformat()


def ensure_utc(value: datetime | None) -> datetime | None:
    if value is None:
        return None
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


def sanitize_text(value: str) -> str:
    """Strip ASCII control characters (except newline/tab) and trim edges."""
    cleaned = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]", "", value)
    return cleaned.strip()
