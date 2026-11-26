"""Minimal GitHub REST client: pagination, retries, rate-limit handling.

Uses only the standard library. The HTTP layer is a swappable `transport`
callable, which keeps the client trivially testable without any network.
"""
from __future__ import annotations

import base64
import json
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from typing import Any, Callable, Iterator

API = "https://api.github.com"

# (method, url, headers, body, timeout) -> (status, lowercase_headers, body_bytes)
Transport = Callable[[str, str, dict, "bytes | None", float], "tuple[int, dict, bytes]"]


class GitHubError(Exception):
    """Any non-success response from GitHub."""


class NotFound(GitHubError):
    """HTTP 404."""


def urllib_transport(method: str, url: str, headers: dict, body: bytes | None, timeout: float):
    req = urllib.request.Request(url, data=body, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:  # nosec B310 - fixed https host
            return resp.status, {k.lower(): v for k, v in resp.headers.items()}, resp.read()
    except urllib.error.HTTPError as e:
        return e.code, {k.lower(): v for k, v in e.headers.items()}, e.read()
    except urllib.error.URLError as e:
        raise GitHubError(f"Network error: {e.reason}") from e


_NEXT_RE = re.compile(r'<([^>]+)>;\s*rel="next"')


class GitHubClient:
    def __init__(
        self,
        token: str | None = None,
        base_url: str = API,
        transport: Transport = urllib_transport,
        timeout: float = 20.0,
        max_retries: int = 3,
        sleep: Callable[[float], None] = time.sleep,
        max_rate_wait: float = 60.0,
    ):
        self.base_url = base_url.rstrip("/")
        self._transport = transport
        self._timeout = timeout
        self._max_retries = max_retries
        self._sleep = sleep
        self._max_rate_wait = max_rate_wait
        self._headers = {
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
            "User-Agent": "profile-automator",
        }
        if token:
            self._headers["Authorization"] = f"Bearer {token}"

    # --- context-manager sugar so callers can use `with GitHubClient() as c:` ---
    def __enter__(self) -> "GitHubClient":
        return self

    def __exit__(self, *exc) -> None:
        return None

    # --------------------------------------------------------------------------
    def _rate_limit_wait(self, headers: dict) -> float:
        if "retry-after" in headers:
            return float(headers["retry-after"])
        reset = headers.get("x-ratelimit-reset")
        if reset:
            return max(0.0, float(reset) - time.time()) + 1
        return 5.0

    def _request(self, method: str, path_or_url: str, params: dict | None = None, json_body: Any = None):
        url = path_or_url if path_or_url.startswith("http") else f"{self.base_url}{path_or_url}"
        if params:
            sep = "&" if "?" in url else "?"
            url += sep + urllib.parse.urlencode(params)
        body = json.dumps(json_body).encode() if json_body is not None else None
        headers = dict(self._headers)
        if body is not None:
            headers["Content-Type"] = "application/json"

        for attempt in range(self._max_retries + 1):
            status, resp_headers, data = self._transport(method, url, headers, body, self._timeout)
            if status == 404:
                raise NotFound(f"404 Not Found: {url}")
            rate_limited = status == 429 or (status == 403 and resp_headers.get("x-ratelimit-remaining") == "0")
            if rate_limited:
                wait = self._rate_limit_wait(resp_headers)
                if attempt == self._max_retries or wait > self._max_rate_wait:
                    raise GitHubError(f"Rate limited (retry in {wait:.0f}s). Provide a GITHUB_TOKEN.")
                self._sleep(wait)
                continue
            if status >= 500 and attempt < self._max_retries:
                self._sleep(2**attempt)
                continue
            if status >= 400:
                raise GitHubError(f"{status} from GitHub: {data[:200].decode(errors='replace')}")
            return resp_headers, data
        raise GitHubError("Exhausted retries")  # pragma: no cover

    def _get_json(self, path: str, params: dict | None = None):
        _, data = self._request("GET", path, params)
        return json.loads(data) if data else None

    def _paginate(self, path: str, params: dict | None = None, max_pages: int = 10) -> Iterator[Any]:
        url: str | None = path
        for _ in range(max_pages):
            headers, data = self._request("GET", url, params)
            params = None  # the "next" URL already carries the query string
            yield from json.loads(data)
            m = _NEXT_RE.search(headers.get("link", ""))
            if not m:
                return
            url = m.group(1)

    # --- API surface used by the project -----------------------------------------
    def get_user(self, username: str) -> dict:
        return self._get_json(f"/users/{username}")

    def list_repos(self, username: str) -> list[dict]:
        return list(self._paginate(f"/users/{username}/repos", {"per_page": 100, "type": "owner", "sort": "pushed"}))

    def get_tree(self, full_name: str, branch: str) -> list[str]:
        """All file paths on a branch. Empty list for empty/unreadable repos."""
        try:
            data = self._get_json(f"/repos/{full_name}/git/trees/{branch}", {"recursive": 1})
        except GitHubError:
            return []
        return [item["path"] for item in (data or {}).get("tree", []) if item.get("type") == "blob"]

    def count_merged_external_prs(self, username: str) -> int:
        q = f"author:{username} type:pr is:merged -user:{username}"
        data = self._get_json("/search/issues", {"q": q, "per_page": 1})
        return int((data or {}).get("total_count", 0))

    def get_public_events(self, username: str) -> list[dict]:
        return self._get_json(f"/users/{username}/events/public", {"per_page": 30}) or []

    def get_file(self, full_name: str, path: str, branch: str | None = None) -> tuple[str, str] | None:
        """Return (decoded_content, sha) or None when the file doesn't exist."""
        try:
            data = self._get_json(f"/repos/{full_name}/contents/{path}", {"ref": branch} if branch else None)
        except NotFound:
            return None
        return base64.b64decode(data["content"]).decode("utf-8"), data["sha"]

    def put_file(self, full_name: str, path: str, content: str, message: str,
                 sha: str | None = None, branch: str | None = None) -> None:
        body: dict[str, Any] = {"message": message, "content": base64.b64encode(content.encode()).decode()}
        if sha:
            body["sha"] = sha
        if branch:
            body["branch"] = branch
        self._request("PUT", f"/repos/{full_name}/contents/{path}", json_body=body)
