"""Offline stand-ins for GitHub so tests never touch the network."""
import base64
import json

USER = {"login": "octo", "name": "Octo Cat", "bio": "Backend dev", "blog": "https://octo.dev",
        "location": "Karachi", "followers": 12, "public_repos": 3, "created_at": "2020-05-01T00:00:00Z",
        "html_url": "https://github.com/octo"}

def repo(name, stars=0, lang="Python", topics=(), desc="A useful project for testing", fork=False,
         pushed="2026-11-01T00:00:00Z", lic=True):
    return {"name": name, "full_name": f"octo/{name}", "html_url": f"https://github.com/octo/{name}",
            "description": desc, "language": lang, "stargazers_count": stars, "forks_count": 0,
            "topics": list(topics), "pushed_at": pushed, "fork": fork, "archived": False,
            "license": {"spdx_id": "MIT"} if lic else None, "default_branch": "main"}

REPOS = [
    repo("octo", stars=0, desc=None, lic=False),  # profile README repo, weak
    repo("great-api", stars=5, topics=("python", "fastapi", "api")),
    repo("forked-thing", fork=True),
]
TREES = {
    "octo/great-api": ["README.md", "LICENSE", "tests/test_api.py", ".github/workflows/ci.yml", "app/main.py"],
    "octo/octo": ["README.md"],
}
EVENTS = [
    {"type": "PushEvent", "repo": {"name": "octo/great-api"}, "created_at": "2026-11-20T10:00:00Z",
     "payload": {"size": 3}},
    {"type": "PullRequestEvent", "repo": {"name": "django/django"}, "created_at": "2026-11-18T10:00:00Z",
     "payload": {"action": "closed", "pull_request": {"merged": True}}},
    {"type": "WatchEvent", "repo": {"name": "x/y"}, "created_at": "2026-11-17T10:00:00Z", "payload": {}},
]


class FakeClient:
    """Implements the GitHubClient methods used by service/updater/api."""
    def __init__(self):
        self.files = {}   # (full_name, path) -> (content, sha)
        self.puts = []
    def __enter__(self): return self
    def __exit__(self, *a): return None
    def get_user(self, u):
        from profile_automator.github_client import NotFound
        if u != "octo":
            raise NotFound(u)
        return dict(USER)
    def list_repos(self, u): return REPOS
    def get_tree(self, full, branch): return TREES.get(full, [])
    def count_merged_external_prs(self, u): return 7
    def get_public_events(self, u): return EVENTS
    def get_file(self, full, path, branch=None): return self.files.get((full, path))
    def put_file(self, full, path, content, message, sha=None, branch=None):
        self.puts.append((full, path, content, sha)); self.files[(full, path)] = (content, "newsha")


def make_transport(routes):
    """routes: list of (substring, [(status, headers, body_obj), ...]) consumed in order per match."""
    calls = []
    state = {sub: list(resps) for sub, resps in routes}
    def transport(method, url, headers, body, timeout):
        calls.append((method, url, json.loads(body) if body else None))
        for sub, resps in state.items():
            if sub in url and resps:
                status, hdrs, obj = resps.pop(0) if len(resps) > 1 else resps[0]
                return status, {k.lower(): v for k, v in hdrs.items()}, json.dumps(obj).encode()
        return 404, {}, b"{}"
    transport.calls = calls
    return transport

def b64(s): return base64.b64encode(s.encode()).decode()
