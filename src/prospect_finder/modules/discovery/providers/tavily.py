from datetime import UTC, datetime
from email.utils import parsedate_to_datetime
from ipaddress import ip_address

import httpx
from pydantic import BaseModel, HttpUrl

from prospect_finder.core.config import settings
from prospect_finder.modules.discovery.criteria import SEARCH_RESULTS


class Page(BaseModel):
    url: str
    published_date: str | None = None
    raw_content: str | None = None

    def date(self) -> datetime | None:
        if not self.published_date:
            return None
        try:
            try:
                date = datetime.fromisoformat(self.published_date)
            except ValueError:
                date = parsedate_to_datetime(self.published_date)
            return date if date.tzinfo else date.replace(tzinfo=UTC)
        except ValueError, OverflowError, TypeError:
            return None


class Response(BaseModel):
    results: list[Page]


def public_url(value: str) -> bool:
    try:
        url = HttpUrl(value)
    except ValueError:
        return False
    host = url.host or ""
    if url.username or url.password or url.port not in (80, 443):
        return False
    try:
        return ip_address(host.strip("[]")).is_global
    except ValueError:
        return "." in host and not host.endswith((".local", ".localhost", ".internal"))


def request(
    client: httpx.Client, endpoint: str, payload: dict[str, object]
) -> list[Page]:
    key = settings.tavily_api_key.get_secret_value()
    response = client.post(
        "https://api.tavily.com/" + endpoint,
        headers={"Authorization": f"Bearer {key}"},
        json=payload,
    )
    response.raise_for_status()
    return Response.model_validate_json(response.content).results


def search(client: httpx.Client, query: str) -> list[Page]:
    pages = request(
        client,
        "search",
        {
            "query": query,
            "search_depth": "basic",
            "time_range": "month",
            "max_results": SEARCH_RESULTS,
        },
    )
    return [p for p in pages if public_url(p.url)]


def extract(client: httpx.Client, urls: list[str]) -> list[Page]:
    pages = request(
        client,
        "extract",
        {"urls": urls, "extract_depth": "basic", "format": "markdown"},
    )
    return [
        p for p in pages if p.url in urls and p.raw_content and p.raw_content.strip()
    ]
