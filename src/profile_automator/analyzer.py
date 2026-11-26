"""Scores repositories the way a recruiter skimming your profile would judge them."""
from __future__ import annotations

import re
from datetime import datetime, timezone

from .models import Repo, RepoScore

# Total = 100. Weighted toward the signals recruiters actually open a repo to check.
WEIGHTS = {
    "description": 10,
    "topics": 10,
    "readme": 20,
    "license": 10,
    "ci": 15,
    "tests": 15,
    "recent_activity": 10,
    "social_proof": 10,
}

_README_NAMES = {"readme.md", "readme.rst", "readme.txt", "readme"}
_CI_FILES = {".travis.yml", ".gitlab-ci.yml", "jenkinsfile", ".circleci/config.yml", "azure-pipelines.yml"}
_TEST_RE = re.compile(
    r"(^|/)(tests?|__tests__|spec|specs)/"
    r"|(^|/)test_[^/]+\.py$|_test\.(py|go)$"
    r"|\.(test|spec)\.[cm]?[jt]sx?$"
)

SUGGESTIONS = {
    "description": "Add a one-line description so the repo is understandable at a glance.",
    "topics": "Add at least 3 topics (tech stack, domain) so the repo is discoverable.",
    "readme": "Add a README: what it does, how to run it, a screenshot/demo, and tech used.",
    "license": "Add a LICENSE file (MIT/Apache-2.0 are safe defaults).",
    "ci": "Add a CI workflow (GitHub Actions) and a status badge to the README.",
    "tests": "Add automated tests; recruiters look for them as evidence of engineering habits.",
    "recent_activity": "Push a meaningful update; repos untouched for 6+ months look abandoned.",
    "social_proof": "Share the project (dev.to, Reddit, LinkedIn) to earn its first stars.",
}


def inspect_tree(repo: Repo, paths: list[str]) -> None:
    """Derive README / CI / test presence from a repo's file listing."""
    lower = [p.lower() for p in paths]
    repo.inspected = True
    repo.has_readme = any(p in _README_NAMES for p in lower)
    repo.has_ci = any(
        (p.startswith(".github/workflows/") and p.endswith((".yml", ".yaml"))) or p in _CI_FILES
        for p in lower
    )
    repo.has_tests = any(_TEST_RE.search(p) for p in lower)


def score_repo(repo: Repo, now: datetime | None = None) -> RepoScore:
    now = now or datetime.now(timezone.utc)
    recent = bool(repo.pushed_at and (now - repo.pushed_at).days <= 180)
    checks = {
        "description": bool(repo.description and len(repo.description.strip()) >= 10),
        "topics": len(repo.topics) >= 3,
        "readme": repo.has_readme,
        "license": bool(repo.license),
        "ci": repo.has_ci,
        "tests": repo.has_tests,
        "recent_activity": recent,
        "social_proof": repo.stars >= 1 or repo.forks >= 1,
    }
    score = sum(WEIGHTS[k] for k, ok in checks.items() if ok)
    suggestions = [SUGGESTIONS[k] for k, ok in checks.items() if not ok]
    return RepoScore(repo=repo, score=score, checks=checks, suggestions=suggestions)


def profile_checks(user: dict, scores: list[RepoScore], repo_names: list[str], now: datetime | None = None):
    """Account-level checks. Returns (checks, suggestions)."""
    now = now or datetime.now(timezone.utc)
    login = (user.get("login") or "").lower()
    last_push = max((s.repo.pushed_at for s in scores if s.repo.pushed_at), default=None)
    checks = {
        "has_name": bool(user.get("name")),
        "has_bio": bool(user.get("bio")),
        "has_location": bool(user.get("location")),
        "has_website_or_linkedin": bool(user.get("blog")),
        "has_profile_readme": login in [n.lower() for n in repo_names],
        "has_3_strong_repos": sum(1 for s in scores if s.score >= 70) >= 3,
        "active_last_30_days": bool(last_push and (now - last_push).days <= 30),
    }
    msgs = {
        "has_name": "Set your real name in your GitHub profile.",
        "has_bio": "Write a short bio: role, stack, and what you're looking for.",
        "has_location": "Add your location (or 'Remote') so recruiters can filter you.",
        "has_website_or_linkedin": "Add a portfolio/LinkedIn link in the website field.",
        "has_profile_readme": f"Create a repo named '{user.get('login')}' with a README to get a profile landing page.",
        "has_3_strong_repos": "Get 3 repos to a score of 70+ (README, tests, CI, license) and pin them.",
        "active_last_30_days": "Commit something this month; a green graph signals you're active.",
    }
    return checks, [msgs[k] for k, ok in checks.items() if not ok]
