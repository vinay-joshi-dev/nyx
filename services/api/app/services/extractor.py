"""SSRF-safe web page fetcher and HTML metadata/text extractor respecting robots.txt."""

import hashlib
from dataclasses import dataclass
from datetime import datetime
from urllib.parse import urljoin, urlparse
from urllib.robotparser import RobotFileParser

import httpx
from bs4 import BeautifulSoup

from app.core.config import get_settings
from app.core.errors import ValidationError
from app.core.ssrf import canonicalize_url, sanitize_untrusted_text, validate_public_url

_USER_AGENT = "NyxResearchBot/1.0 (+https://nyx.research/bot)"


@dataclass
class ExtractedSourceData:
    url: str
    canonical_url: str
    domain: str
    title: str
    author: str | None
    published_at: datetime | None
    clean_text: str
    raw_excerpt: str
    content_hash: str
    robots_allowed: bool
    retrieval_status: str


async def check_robots_allowed(url: str, client: httpx.AsyncClient) -> bool:
    """Check robots.txt for the target URL; allow if robots.txt is absent or permissive."""
    parsed = urlparse(url)
    robots_url = f"{parsed.scheme}://{parsed.netloc}/robots.txt"
    try:
        validate_public_url(robots_url, resolve_dns=True)
        resp = await client.get(robots_url, timeout=5.0)
        if resp.status_code >= 400:
            return True
        rp = RobotFileParser()
        rp.parse(resp.text.splitlines())
        return rp.can_fetch(_USER_AGENT, url) and rp.can_fetch("*", url)
    except Exception:
        return True


def _parse_html_metadata(html: str, fallback_title: str) -> tuple[str, str | None, datetime | None, str]:
    soup = BeautifulSoup(html, "lxml")

    for tag in soup(["script", "style", "noscript", "svg", "nav", "footer", "aside"]):
        tag.decompose()

    title = fallback_title
    if soup.title and soup.title.string:
        title = soup.title.string.strip()[:500]
    og_title = soup.find("meta", attrs={"property": "og:title"})
    if og_title and og_title.get("content"):
        title = str(og_title["content"]).strip()[:500]

    author: str | None = None
    for attr_key, attr_val in [("name", "author"), ("property", "article:author")]:
        tag = soup.find("meta", attrs={attr_key: attr_val})
        if tag and tag.get("content"):
            author = str(tag["content"]).strip()[:200]
            break

    published_at: datetime | None = None
    for attr_key, attr_val in [
        ("property", "article:published_time"),
        ("name", "pubdate"),
        ("name", "publish-date"),
        ("name", "date"),
    ]:
        tag = soup.find("meta", attrs={attr_key: attr_val})
        if tag and tag.get("content"):
            try:
                published_at = datetime.fromisoformat(str(tag["content"]).strip().replace("Z", "+00:00"))
                break
            except ValueError:
                pass
    if published_at is None:
        time_tag = soup.find("time", attrs={"datetime": True})
        if time_tag:
            try:
                published_at = datetime.fromisoformat(str(time_tag["datetime"]).strip().replace("Z", "+00:00"))
            except ValueError:
                pass

    article = soup.find("article") or soup.find("main") or soup.body or soup
    paragraphs = [p.get_text(" ", strip=True) for p in article.find_all(["p", "h1", "h2", "h3", "li"])]
    text = "\n".join(line for line in paragraphs if len(line) > 25)
    if not text:
        text = article.get_text("\n", strip=True)
    return title, author, published_at, text


async def fetch_and_extract_source(
    url: str,
    *,
    fallback_title: str = "",
    fallback_snippet: str = "",
    fallback_raw_content: str = "",
    fallback_published_at: datetime | None = None,
) -> ExtractedSourceData:
    """Safely validate URL, check robots.txt, fetch HTML with redirect SSRF checks, and extract clean text."""
    settings = get_settings()
    canonical = canonicalize_url(url)
    domain = (urlparse(canonical).hostname or "").lower()

    try:
        validate_public_url(url, resolve_dns=True)
    except ValidationError:
        return ExtractedSourceData(
            url=url,
            canonical_url=canonical,
            domain=domain,
            title=fallback_title or domain or url,
            author=None,
            published_at=fallback_published_at,
            clean_text="",
            raw_excerpt="",
            content_hash=hashlib.sha256(canonical.encode("utf-8")).hexdigest(),
            robots_allowed=False,
            retrieval_status="blocked_ssrf",
        )

    clean_text = sanitize_untrusted_text(fallback_raw_content or fallback_snippet, settings.max_extracted_chars)
    title = fallback_title or domain or url
    author: str | None = None
    published_at = fallback_published_at
    robots_allowed = True
    retrieval_status = "fallback_snippet"

    headers = {"User-Agent": _USER_AGENT, "Accept": "text/html,application/xhtml+xml;q=0.9,*/*;q=0.8"}
    try:
        async with httpx.AsyncClient(
            timeout=settings.http_fetch_timeout_seconds,
            follow_redirects=False,
            headers=headers,
        ) as client:
            robots_allowed = await check_robots_allowed(url, client)
            if not robots_allowed:
                # Respect robots.txt: do not fetch page directly; rely only on search snippet if non-empty
                content_hash = hashlib.sha256((clean_text or canonical).encode("utf-8")).hexdigest()
                return ExtractedSourceData(
                    url=url,
                    canonical_url=canonical,
                    domain=domain,
                    title=title,
                    author=None,
                    published_at=published_at,
                    clean_text=sanitize_untrusted_text(fallback_snippet, settings.max_extracted_chars),
                    raw_excerpt=sanitize_untrusted_text(fallback_snippet, 1200),
                    content_hash=content_hash,
                    robots_allowed=False,
                    retrieval_status="robots_restricted",
                )

            current_url = url
            resp: httpx.Response | None = None
            for _ in range(4):
                validate_public_url(current_url, resolve_dns=True)
                resp = await client.get(current_url)
                if resp.is_redirect and resp.headers.get("location"):
                    current_url = urljoin(current_url, resp.headers["location"])
                    continue
                break

            if resp is not None and resp.status_code < 400 and "html" in resp.headers.get("content-type", "").lower():
                parsed_title, parsed_author, parsed_date, extracted = _parse_html_metadata(resp.text, title)
                title = parsed_title or title
                author = parsed_author
                published_at = parsed_date or published_at
                sanitized = sanitize_untrusted_text(extracted, settings.max_extracted_chars)
                if len(sanitized) > len(clean_text):
                    clean_text = sanitized
                retrieval_status = "extracted"
            elif resp is not None and resp.status_code >= 400:
                retrieval_status = f"http_{resp.status_code}"
    except ValidationError:
        retrieval_status = "blocked_redirect_ssrf"
    except Exception:
        if clean_text:
            retrieval_status = "search_content_only"
        else:
            retrieval_status = "fetch_failed"

    content_hash = hashlib.sha256((clean_text or canonical).encode("utf-8")).hexdigest()
    return ExtractedSourceData(
        url=url,
        canonical_url=canonical,
        domain=domain,
        title=title[:500],
        author=author,
        published_at=published_at,
        clean_text=clean_text,
        raw_excerpt=(clean_text[:1200] if clean_text else sanitize_untrusted_text(fallback_snippet, 1200)),
        content_hash=content_hash,
        robots_allowed=robots_allowed,
        retrieval_status=retrieval_status,
    )
