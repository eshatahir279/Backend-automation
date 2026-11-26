"""Orchestration: fetch data from GitHub and assemble a ProfileReport."""
from __future__ import annotations

from collections import Counter
from datetime import datetime, timezone

from .analyzer import inspect_tree, profile_checks, score_repo
from .github_client import GitHubClient, GitHubError
from .models import ProfileReport, Repo

_EPOCH = datetime(1970, 1, 1, tzinfo=timezone.utc)


def build_report(client: GitHubClient, username: str, max_deep: int = 15,
                 now: datetime | None = None) -> ProfileReport:
    """Collect everything needed for the audit and README.

    `max_deep` caps how many repos get a full file-tree inspection (one API
    call each) so the tool stays well inside GitHub's rate limits.
    """
    now = now or datetime.now(timezone.utc)
    user = client.get_user(username)
    all_repos = [Repo.from_api(r) for r in client.list_repos(username)]
    repo_names = [r.name for r in all_repos]
    own = [r for r in all_repos if not r.fork and not r.archived]

    candidates = sorted(own, key=lambda r: (r.stars, r.pushed_at or _EPOCH), reverse=True)[:max_deep]
    for repo in candidates:
        inspect_tree(repo, client.get_tree(repo.full_name, repo.default_branch))

    scores = sorted(
        (score_repo(r, now) for r in own),
        key=lambda s: (s.repo.inspected, s.score, s.repo.stars),
        reverse=True,
    )

    languages = Counter(r.language for r in own if r.language).most_common(6)

    try:
        merged_prs = client.count_merged_external_prs(username)
    except GitHubError:
        merged_prs = 0
    try:
        events = client.get_public_events(username)
    except GitHubError:
        events = []

    checks, suggestions = profile_checks(user, scores, repo_names, now)
    inspected = [s.score for s in scores if s.repo.inspected][:6]
    repo_part = sum(inspected) / len(inspected) if inspected else 0
    profile_part = 100 * sum(checks.values()) / len(checks)
    strength = round(0.6 * repo_part + 0.4 * profile_part)

    return ProfileReport(
        user=user,
        repos=scores,
        languages=languages,
        merged_external_prs=merged_prs,
        events=events,
        profile_checks=checks,
        profile_suggestions=suggestions,
        strength=strength,
        generated_at=now.date().isoformat(),
    )
