"""Plain data models shared across the package."""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime


def parse_ts(value: str | None) -> datetime | None:
    """Parse GitHub's ISO-8601 timestamps (handles the trailing 'Z' on Python 3.10)."""
    if not value:
        return None
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


@dataclass
class Repo:
    name: str
    full_name: str
    html_url: str
    description: str | None = None
    language: str | None = None
    stars: int = 0
    forks: int = 0
    topics: list[str] = field(default_factory=list)
    pushed_at: datetime | None = None
    fork: bool = False
    archived: bool = False
    license: str | None = None
    homepage: str | None = None
    default_branch: str = "main"
    # Filled in by analyzer.inspect_tree() after a deep look at the file tree.
    inspected: bool = False
    has_readme: bool = False
    has_ci: bool = False
    has_tests: bool = False

    @classmethod
    def from_api(cls, d: dict) -> "Repo":
        lic = d.get("license") or {}
        return cls(
            name=d["name"],
            full_name=d["full_name"],
            html_url=d["html_url"],
            description=d.get("description"),
            language=d.get("language"),
            stars=d.get("stargazers_count", 0),
            forks=d.get("forks_count", 0),
            topics=list(d.get("topics") or []),
            pushed_at=parse_ts(d.get("pushed_at")),
            fork=bool(d.get("fork")),
            archived=bool(d.get("archived")),
            license=lic.get("spdx_id") or lic.get("name"),
            homepage=d.get("homepage") or None,
            default_branch=d.get("default_branch") or "main",
        )


@dataclass
class RepoScore:
    repo: Repo
    score: int
    checks: dict[str, bool]
    suggestions: list[str]

    def to_dict(self) -> dict:
        return {
            "name": self.repo.name,
            "url": self.repo.html_url,
            "description": self.repo.description,
            "language": self.repo.language,
            "stars": self.repo.stars,
            "topics": self.repo.topics,
            "inspected": self.repo.inspected,
            "score": self.score,
            "checks": self.checks,
            "suggestions": self.suggestions,
        }


@dataclass
class ProfileReport:
    user: dict
    repos: list[RepoScore]
    languages: list[tuple[str, int]]
    merged_external_prs: int
    events: list[dict]
    profile_checks: dict[str, bool]
    profile_suggestions: list[str]
    strength: int
    generated_at: str

    def to_dict(self) -> dict:
        return {
            "user": {
                k: self.user.get(k)
                for k in ("login", "name", "bio", "blog", "location", "followers", "public_repos", "html_url")
            },
            "strength": self.strength,
            "generated_at": self.generated_at,
            "merged_external_prs": self.merged_external_prs,
            "languages": [{"name": n, "repos": c} for n, c in self.languages],
            "profile_checks": self.profile_checks,
            "profile_suggestions": self.profile_suggestions,
            "repos": [r.to_dict() for r in self.repos],
        }
