from __future__ import annotations

import re
from urllib.parse import urlparse

USERNAME_PATTERN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{2,49}$")
CREDENTIAL_REF_PATTERN = re.compile(r"^[A-Za-z0-9_.:/\-]{1,120}$")
SECRET_LIKE_PREFIXES = (
    "ghp_",
    "gho_",
    "ghu_",
    "ghs_",
    "github_pat_",
    "akia",
    "asia",
    "sk-",
    "xoxb-",
    "xoxp-",
    "glsa_",
    "eyj",
)


def validate_endpoint_url(value: str | None) -> str | None:
    """Validate optional HTTP/HTTPS endpoint URL and reject embedded credentials."""
    if value is None:
        return None
    cleaned = value.strip()
    if not cleaned:
        return None
    if any(ch.isspace() or ord(ch) < 32 for ch in cleaned):
        raise ValueError("Endpoint URL must not contain whitespace or control characters.")

    parsed = urlparse(cleaned)
    if parsed.scheme not in {"http", "https"}:
        raise ValueError("Endpoint URL must start with http:// or https://.")
    if not parsed.netloc or not parsed.hostname:
        raise ValueError("Endpoint URL must include a valid hostname.")
    if parsed.username or parsed.password:
        raise ValueError(
            "Endpoint URL must not include embedded usernames or passwords."
        )
    return cleaned


def validate_credential_reference(value: str | None) -> str | None:
    """Ensure credential_reference is a pointer key name, never a raw secret token."""
    if value is None:
        return None
    cleaned = value.strip()
    if not cleaned:
        return None
    if not CREDENTIAL_REF_PATTERN.match(cleaned):
        raise ValueError(
            "Credential reference may only contain letters, digits, '_', '.', ':', '/', and '-'."
        )
    lowered = cleaned.lower()
    if any(lowered.startswith(prefix) for prefix in SECRET_LIKE_PREFIXES):
        raise ValueError(
            "Do not enter raw API tokens, keys, or JWTs. Enter a secret reference name only (e.g., JENKINS_API_TOKEN)."
        )
    return cleaned
