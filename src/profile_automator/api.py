"""Optional REST API (FastAPI). Install with: pip install '.[api]'"""
from __future__ import annotations

import os
import re
import time
from typing import Callable

from fastapi import FastAPI, HTTPException
from fastapi.responses import PlainTextResponse

from . import __version__
from .github_client import GitHubClient, GitHubError, NotFound
from .models import ProfileReport
from .readme_builder import ProfileConfig, render_readme
from .service import build_report

_USERNAME_RE = re.compile(r"^[A-Za-z0-9](?:[A-Za-z0-9-]{0,38})$")


def create_app(client_factory: Callable[[], GitHubClient] | None = None, cache_ttl: float = 300) -> FastAPI:
    app = FastAPI(title="GitHub Profile Automator", version=__version__)
    factory = client_factory or (lambda: GitHubClient(token=os.getenv("GITHUB_TOKEN")))
    cache: dict[str, tuple[float, ProfileReport]] = {}

    def get_report(username: str) -> ProfileReport:
        if not _USERNAME_RE.match(username):
            raise HTTPException(422, "Invalid GitHub username")
        hit = cache.get(username.lower())
        if hit and time.monotonic() - hit[0] < cache_ttl:
            return hit[1]
        try:
            with factory() as client:
                report = build_report(client, username)
        except NotFound:
            raise HTTPException(404, f"GitHub user '{username}' not found")
        except GitHubError as e:
            raise HTTPException(502, str(e))
        cache[username.lower()] = (time.monotonic(), report)
        return report

    @app.get("/health")
    def health():
        return {"status": "ok", "version": __version__}

    @app.get("/profiles/{username}/report")
    def report(username: str):
        return get_report(username).to_dict()

    @app.get("/profiles/{username}/readme", response_class=PlainTextResponse)
    def readme(username: str):
        return PlainTextResponse(render_readme(get_report(username), ProfileConfig()), media_type="text/markdown")

    return app


app = create_app()
