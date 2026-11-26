"""Command-line interface: audit | readme | update | serve."""
from __future__ import annotations

import argparse
import json
import os
import sys

from .github_client import GitHubClient, GitHubError
from .readme_builder import ProfileConfig, render_readme
from .service import build_report
from .updater import push_readme


def _client() -> GitHubClient:
    return GitHubClient(token=os.getenv("GITHUB_TOKEN"))


def _print_audit(report) -> None:
    print(f"\nProfile strength for @{report.user['login']}: {report.strength}/100\n")
    print("Account checklist")
    for key, ok in report.profile_checks.items():
        print(f"  [{'x' if ok else ' '}] {key.replace('_', ' ')}")
    if report.profile_suggestions:
        print("\nAccount fixes")
        for s in report.profile_suggestions:
            print(f"  - {s}")
    print("\nRepositories (best first)")
    for s in report.repos[:10]:
        flag = "" if s.repo.inspected else "  (not deeply inspected)"
        print(f"\n  {s.repo.name}  —  {s.score}/100{flag}")
        for tip in s.suggestions[:3] if s.repo.inspected else []:
            print(f"      · {tip}")
    print()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="profile-automator", description=__doc__)
    sub = parser.add_subparsers(dest="cmd", required=True)

    a = sub.add_parser("audit", help="Score your profile and repos, with fix suggestions")
    a.add_argument("username")
    a.add_argument("--json", action="store_true", help="Machine-readable output")

    for name, help_ in (("readme", "Generate the profile README"), ("update", "Generate and publish it")):
        p = sub.add_parser(name, help=help_)
        p.add_argument("username")
        p.add_argument("--config", help="Path to profile.json (name, tagline, links, ...)")
        if name == "readme":
            p.add_argument("--output", "-o", help="Write to file instead of stdout")
        else:
            p.add_argument("--repo", help="Target repo name (default: same as username)")
            p.add_argument("--dry-run", action="store_true", help="Print instead of committing")

    s = sub.add_parser("serve", help="Run the REST API (needs: pip install '.[api]')")
    s.add_argument("--host", default="127.0.0.1")
    s.add_argument("--port", type=int, default=8000)

    args = parser.parse_args(argv)

    try:
        if args.cmd == "serve":
            import uvicorn
            uvicorn.run("profile_automator.api:app", host=args.host, port=args.port)
            return 0

        with _client() as client:
            report = build_report(client, args.username)
            if args.cmd == "audit":
                print(json.dumps(report.to_dict(), indent=2)) if args.json else _print_audit(report)
                return 0

            readme = render_readme(report, ProfileConfig.from_file(args.config))
            if args.cmd == "readme":
                if args.output:
                    with open(args.output, "w", encoding="utf-8") as f:
                        f.write(readme)
                    print(f"Wrote {args.output}")
                else:
                    print(readme)
                return 0

            if args.dry_run:
                print(readme)
                return 0
            changed = push_readme(client, args.username, readme, repo=args.repo)
            print("README updated." if changed else "README already up to date.")
            return 0
    except GitHubError as e:
        print(f"error: {e}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
