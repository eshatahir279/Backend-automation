"""Publishes the generated README to the user's special `<user>/<user>` repo."""
from __future__ import annotations

from .github_client import GitHubClient


def push_readme(client: GitHubClient, owner: str, content: str, repo: str | None = None,
                path: str = "README.md", branch: str | None = None) -> bool:
    """Commit `content` if it differs from what's already there. Returns True if a commit was made."""
    full_name = f"{owner}/{repo or owner}"
    existing = client.get_file(full_name, path, branch)
    if existing and existing[0] == content:
        return False
    client.put_file(
        full_name, path, content,
        message="chore: refresh profile README [automated]",
        sha=existing[1] if existing else None,
        branch=branch,
    )
    return True
