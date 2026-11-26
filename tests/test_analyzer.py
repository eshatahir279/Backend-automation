import unittest
from datetime import datetime, timezone
from profile_automator.analyzer import inspect_tree, score_repo, WEIGHTS
from profile_automator.models import Repo
from tests.fakes import REPOS, TREES

NOW = datetime(2026, 11, 26, tzinfo=timezone.utc)


class AnalyzerTests(unittest.TestCase):
    def test_weights_total_100(self):
        self.assertEqual(sum(WEIGHTS.values()), 100)

    def test_inspect_tree_detects_signals(self):
        r = Repo.from_api(REPOS[1])
        inspect_tree(r, TREES["octo/great-api"])
        self.assertTrue(r.inspected and r.has_readme and r.has_ci and r.has_tests)

    def test_test_detection_variants(self):
        for path in ["src/app.test.ts", "pkg/foo_test.go", "__tests__/a.js", "test_x.py"]:
            r = Repo.from_api(REPOS[0]); inspect_tree(r, [path]); self.assertTrue(r.has_tests, path)
        r = Repo.from_api(REPOS[0]); inspect_tree(r, ["latest/notes.md"]); self.assertFalse(r.has_tests)

    def test_strong_repo_scores_100(self):
        r = Repo.from_api(REPOS[1]); inspect_tree(r, TREES["octo/great-api"])
        s = score_repo(r, NOW)
        self.assertEqual(s.score, 100); self.assertEqual(s.suggestions, [])

    def test_weak_repo_gets_suggestions(self):
        r = Repo.from_api(REPOS[0]); inspect_tree(r, ["main.py"])
        s = score_repo(r, NOW)
        self.assertFalse(s.checks["readme"]); self.assertFalse(s.checks["license"])
        self.assertIn("recent_activity", s.checks)
        self.assertGreater(len(s.suggestions), 3)

    def test_stale_repo_loses_activity_points(self):
        d = dict(REPOS[1], pushed_at="2024-01-01T00:00:00Z")
        r = Repo.from_api(d); inspect_tree(r, TREES["octo/great-api"])
        self.assertFalse(score_repo(r, NOW).checks["recent_activity"])
