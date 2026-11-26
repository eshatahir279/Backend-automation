# GitHub Profile Automator

[![CI](https://github.com/eshatahir279/github-profile-automator/actions/workflows/ci.yml/badge.svg)](https://github.com/eshatahir279/github-profile-automator/actions)

A backend automation tool that **audits your GitHub the way a recruiter would** and **keeps your profile README fresh automatically**.

## What it does

| Feature | Details |
|---|---|
| **Repo scoring (0–100)** | Checks description, topics, README, license, CI, tests, recent activity, social proof |
| **Account checklist** | Bio, name, location, website, profile-README repo, 3+ strong repos, 30-day activity |
| **Actionable suggestions** | Every failed check produces a concrete fix |
| **Auto-generated profile README** | Stats, language breakdown, best projects, recent activity |
| **Scheduled publishing** | GitHub Actions cron commits the README only when it changed |
| **REST API** | FastAPI service exposing the report and README as endpoints |

## Architecture

```
GitHubClient ──► service.build_report ──► ProfileReport ──┬─► analyzer (scores)
 (retry, rate-limit,                                      ├─► readme_builder ─► updater (commit)
  pagination, transport DI)                               └─► CLI / FastAPI
```

- **Zero runtime dependencies** for the core (standard library only); FastAPI is an optional extra.
- HTTP is behind an injectable `transport`, so the entire suite runs offline with no mocks of third-party libraries.
- API usage is bounded: one tree call per candidate repo (`max_deep=15`), so it stays within rate limits.

## Quick start

```bash
pip install -e ".[api,dev]"
export GITHUB_TOKEN=ghp_xxx          # optional for public data, recommended (5000 req/h vs 60)

profile-automator audit YOUR_USERNAME                 # scorecard + fixes
profile-automator audit YOUR_USERNAME --json          # machine-readable
cp profile.example.json profile.json                  # edit with your details
profile-automator readme YOUR_USERNAME --config profile.json -o README.out.md
profile-automator update YOUR_USERNAME --config profile.json --dry-run
profile-automator update YOUR_USERNAME --config profile.json   # commits to YOUR_USERNAME/YOUR_USERNAME
profile-automator serve                               # API on http://127.0.0.1:8000/docs
```

## Automate it (daily)

1. Create the special repo named exactly like your username (`YOUR_USERNAME/YOUR_USERNAME`) if it doesn't exist.
2. Push this project to your account and commit your own `profile.json`
   (remove it from `.gitignore` for the Actions run, or generate it in the workflow).
3. Create a **fine-grained personal access token**: repository access to `YOUR_USERNAME/YOUR_USERNAME`,
   permission *Contents: Read and write*.
4. In this repo: **Settings → Secrets and variables → Actions** → add secret `PROFILE_TOKEN`
   (and optionally variable `GH_USERNAME`).
5. Run **Actions → Update profile README → Run workflow** once to test. After that it runs daily.

## API

| Endpoint | Returns |
|---|---|
| `GET /health` | status + version |
| `GET /profiles/{username}/report` | full JSON audit |
| `GET /profiles/{username}/readme` | generated Markdown |

Docker: `docker build -t profile-automator . && docker run -p 8000:8000 -e GITHUB_TOKEN=... profile-automator`

## Tests

```bash
pytest -q
```

## Roadmap ideas

- Pull in pinned-repo GraphQL data and contribution-graph stats
- Open automatic "add LICENSE / CI" pull requests on weak repos
- Weekly e-mail/Slack digest of your profile score
