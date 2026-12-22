"""Polite HTTP client. It honours robots.txt and does not work around access controls."""

import ssl
import time
from urllib.parse import urlsplit
from urllib.robotparser import RobotFileParser

import httpx
from tenacity import retry, retry_if_exception, stop_after_attempt, wait_exponential

USER_AGENT = "Mozilla/5.0 (compatible; research-data-client/0.1)"
DELAY_SECONDS = 1.5
_last_request: dict[str, float] = {}
_robots: dict[str, RobotFileParser] = {}


def _transient(error: BaseException) -> bool:
    if isinstance(error, httpx.HTTPStatusError):
        return error.response.status_code in {429, 500, 502, 503, 504}
    return isinstance(error, httpx.TransportError)


@retry(retry=retry_if_exception(_transient), stop=stop_after_attempt(4),
       wait=wait_exponential(multiplier=2, max=30), reraise=True)
def _request(url: str, params: dict | None = None) -> httpx.Response:
    host = urlsplit(url).netloc
    time.sleep(max(0.0, _last_request.get(host, 0) + DELAY_SECONDS - time.monotonic()))
    try:
        # The default context reads SSL_CERT_FILE, which this environment's proxy needs.
        response = httpx.get(url, params=params, headers={"User-Agent": USER_AGENT}, timeout=60,
                             follow_redirects=True, verify=ssl.create_default_context())
    finally:
        _last_request[host] = time.monotonic()
    response.raise_for_status()
    return response


def _allowed_by_robots(url: str) -> bool:
    parts = urlsplit(url)
    origin = f"{parts.scheme}://{parts.netloc}"
    if origin not in _robots:
        rules = RobotFileParser()
        try:
            rules.parse(_request(f"{origin}/robots.txt").text.splitlines())
        except httpx.HTTPStatusError as e:
            if e.response.status_code >= 500:
                raise
            rules.parse([])  # No robots.txt means no restrictions.
        _robots[origin] = rules
    return _robots[origin].can_fetch(USER_AGENT, url)


def get(url: str, params: dict | None = None, *, api: bool = False) -> httpx.Response:
    """Fetch a URL. Pass ``api=True`` for documented APIs, where robots.txt does not apply."""
    if not api and not _allowed_by_robots(url):
        raise PermissionError(f"robots.txt disallows {url}")
    return _request(url, params)
