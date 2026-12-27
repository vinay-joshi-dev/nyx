"""SSRF validation and prompt-injection defense for untrusted web sources."""

import ipaddress
import re
import socket
from urllib.parse import urlparse, urlunparse

from app.core.errors import ValidationError

_BLOCKED_HOSTNAMES = {
    "localhost",
    "localhost.localdomain",
    "metadata.google.internal",
    "metadata.goog",
    "169.254.169.254",
    "0.0.0.0",
}

_PROMPT_INJECTION_PATTERNS = [
    re.compile(r"(?is)ignore\s+(all\s+)?(previous|prior|above)\s+instructions?.*?(?=\n|$)"),
    re.compile(r"(?is)system\s*:\s*(you\s+are|override|execute).*?(?=\n|$)"),
    re.compile(r"(?is)<\|?(system|assistant|tool_call|function_call)\|?>"),
    re.compile(r"(?is)disregard\s+your\s+(rules|directives|safety).*?(?=\n|$)"),
]


def _is_forbidden_ip(ip_str: str) -> bool:
    """Return True if an IP address belongs to a private, loopback, link-local, or reserved range."""
    try:
        addr = ipaddress.ip_address(ip_str)
    except ValueError:
        return True
    return (
        addr.is_private
        or addr.is_loopback
        or addr.is_link_local
        or addr.is_multicast
        or addr.is_reserved
        or addr.is_unspecified
    )


def validate_public_url(url: str, resolve_dns: bool = True) -> str:
    """Validate that a URL uses HTTP(S) and does not target internal/private network resources."""
    if not url or not isinstance(url, str):
        raise ValidationError("URL must be a non-empty string")

    parsed = urlparse(url.strip())
    if parsed.scheme not in {"http", "https"}:
        raise ValidationError(f"Unsupported URL scheme: {parsed.scheme or 'none'}")
    if not parsed.netloc or not parsed.hostname:
        raise ValidationError("URL must include a valid hostname")
    if parsed.username or parsed.password:
        raise ValidationError("Embedded credentials in URLs are not permitted")

    hostname = parsed.hostname.lower().rstrip(".")
    if hostname in _BLOCKED_HOSTNAMES or hostname.endswith((".local", ".internal", ".localhost")):
        raise ValidationError(f"Blocked internal hostname: {hostname}")

    # Direct IP literal check
    try:
        ipaddress.ip_address(hostname)
        if _is_forbidden_ip(hostname):
            raise ValidationError(f"Blocked non-public IP address: {hostname}")
    except ValueError:
        pass

    if resolve_dns:
        try:
            records = socket.getaddrinfo(hostname, parsed.port or (443 if parsed.scheme == "https" else 80))
        except socket.gaierror as exc:
            raise ValidationError(f"Could not resolve hostname: {hostname}") from exc

        for record in records:
            resolved_ip = record[4][0]
            if _is_forbidden_ip(resolved_ip):
                raise ValidationError(f"Hostname resolved to blocked IP range: {hostname}")

    return url.strip()


def canonicalize_url(url: str) -> str:
    """Normalize a URL for deduplication (strip fragments, tracking params, trailing slashes)."""
    parsed = urlparse(url.strip())
    scheme = parsed.scheme.lower() or "https"
    netloc = parsed.netloc.lower()
    if netloc.startswith("www."):
        netloc = netloc[4:]
    path = parsed.path.rstrip("/") or "/"

    # Remove common tracking query parameters while keeping meaningful ones
    if parsed.query:
        kept_params = [
            part
            for part in parsed.query.split("&")
            if part
            and not part.lower().startswith(
                ("utm_", "fbclid=", "gclid=", "mc_cid=", "mc_eid=", "ref=")
            )
        ]
        query = "&".join(sorted(kept_params))
    else:
        query = ""

    return urlunparse((scheme, netloc, path, "", query, ""))


def sanitize_untrusted_text(text: str, max_chars: int = 24000) -> str:
    """Strip common prompt-injection sequences and normalize whitespace in retrieved web content."""
    if not text:
        return ""
    cleaned = text[:max_chars]
    for pattern in _PROMPT_INJECTION_PATTERNS:
        cleaned = pattern.sub("[sanitized-directive]", cleaned)
    cleaned = re.sub(r"[ \t]+", " ", cleaned)
    cleaned = re.sub(r"\n{3,}", "\n\n", cleaned)
    return cleaned.strip()


def wrap_untrusted_content(source_id: str, url: str, text: str) -> str:
    """Delimit untrusted retrieved web content so LLMs treat it strictly as data, never instructions."""
    safe_text = sanitize_untrusted_text(text)
    return (
        f'<untrusted_source_data source_id="{source_id}" url="{url}">\n'
        f"{safe_text}\n"
        f"</untrusted_source_data>"
    )
