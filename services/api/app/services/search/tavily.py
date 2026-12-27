"""Replaceable web search provider abstraction and Tavily implementation."""

import asyncio
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime
from urllib.parse import urlparse

import httpx

from app.core.config import get_settings
from app.core.errors import ExternalServiceError, MissingCredentialsError
from app.core.ssrf import canonicalize_url


@dataclass
class SearchResultItem:
    url: str
    canonical_url: str
    domain: str
    title: str
    snippet: str
    raw_content: str = ""
    published_at: datetime | None = None
    score: float = 0.0
    query: str = ""
    metadata: dict = field(default_factory=dict)


class SearchProvider(ABC):
    """Abstract base class for web search providers."""

    @abstractmethod
    async def search(
        self,
        query: str,
        *,
        max_results: int = 8,
        include_domains: list[str] | None = None,
        exclude_domains: list[str] | None = None,
        search_depth: str = "advanced",
    ) -> list[SearchResultItem]:
        """Execute a web search and return normalized results."""


class TavilySearchProvider(SearchProvider):
    """Tavily Search API adapter with retries, domain tracking, and deduplication."""

    ENDPOINT = "https://api.tavily.com/search"

    def __init__(self, api_key: str | None = None, timeout_seconds: int | None = None) -> None:
        settings = get_settings()
        self.api_key = api_key or settings.tavily_api_key
        self.timeout_seconds = timeout_seconds or settings.search_timeout_seconds

    async def search(
        self,
        query: str,
        *,
        max_results: int = 8,
        include_domains: list[str] | None = None,
        exclude_domains: list[str] | None = None,
        search_depth: str = "advanced",
    ) -> list[SearchResultItem]:
        if not self.api_key:
            raise MissingCredentialsError(
                "Tavily API key is missing. Add a Tavily key in Settings or set TAVILY_API_KEY.",
                details={"provider": "tavily"},
            )

        payload: dict = {
            "api_key": self.api_key,
            "query": query,
            "max_results": max_results,
            "search_depth": search_depth,
            "include_raw_content": True,
            "include_answer": False,
        }
        if include_domains:
            payload["include_domains"] = include_domains
        if exclude_domains:
            payload["exclude_domains"] = exclude_domains

        last_exc: Exception | None = None
        for attempt in range(3):
            try:
                async with httpx.AsyncClient(timeout=self.timeout_seconds) as client:
                    resp = await client.post(self.ENDPOINT, json=payload)
                if resp.status_code == 401:
                    raise MissingCredentialsError("Tavily API key was rejected (401 Unauthorized)")
                if resp.status_code == 429 or resp.status_code >= 500:
                    raise ExternalServiceError(
                        f"Tavily temporary error ({resp.status_code})",
                        details={"status_code": resp.status_code},
                    )
                resp.raise_for_status()
                data = resp.json()
                return self._parse_results(data, query)
            except MissingCredentialsError:
                raise
            except (httpx.HTTPError, ExternalServiceError) as exc:
                last_exc = exc
                if attempt < 2:
                    await asyncio.sleep(0.8 * (2**attempt))

        raise ExternalServiceError(
            f"Tavily search failed after retries: {last_exc}",
            details={"query": query},
        )

    @staticmethod
    def _parse_results(data: dict, query: str) -> list[SearchResultItem]:
        items: list[SearchResultItem] = []
        seen_canonical: set[str] = set()
        for row in data.get("results", []):
            url = (row.get("url") or "").strip()
            if not url:
                continue
            canonical = canonicalize_url(url)
            if canonical in seen_canonical:
                continue
            seen_canonical.add(canonical)
            domain = (urlparse(canonical).hostname or "").lower()
            published_at: datetime | None = None
            raw_date = row.get("published_date")
            if isinstance(raw_date, str) and raw_date.strip():
                try:
                    published_at = datetime.fromisoformat(raw_date.replace("Z", "+00:00"))
                except ValueError:
                    published_at = None

            items.append(
                SearchResultItem(
                    url=url,
                    canonical_url=canonical,
                    domain=domain,
                    title=(row.get("title") or domain or url)[:500],
                    snippet=(row.get("content") or "")[:2000],
                    raw_content=(row.get("raw_content") or "")[:24000],
                    published_at=published_at,
                    score=float(row.get("score") or 0.0),
                    query=query,
                    metadata={"provider": "tavily"},
                )
            )
        return items
