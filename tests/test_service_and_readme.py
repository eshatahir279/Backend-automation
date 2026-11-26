import json, unittest
from datetime import datetime, timezone
from profile_automator.readme_builder import ProfileConfig, render_readme, select_showcase
from profile_automator.service import build_report
from profile_automator.updater import push_readme
from tests.fakes import FakeClient

NOW = datetime(2026, 11, 26, tzinfo=timezone.utc)


class ServiceTests(unittest.TestCase):
    def setUp(self):
        self.report = build_report(FakeClient(), "octo", now=NOW)

    def test_forks_are_excluded_and_best_repo_first(self):
        names = [s.repo.name for s in self.report.repos]
        self.assertNotIn("forked-thing", names)
        self.assertEqual(names[0], "great-api")

    def test_profile_readme_repo_detected(self):
        self.assertTrue(self.report.profile_checks["has_profile_readme"])

    def test_strength_in_range_and_json_serialisable(self):
        self.assertTrue(0 <= self.report.strength <= 100)
        json.dumps(self.report.to_dict())

    def test_missing_user_propagates_notfound(self):
        from profile_automator.github_client import NotFound
        with self.assertRaises(NotFound):
            build_report(FakeClient(), "ghost")


class ReadmeTests(unittest.TestCase):
    def setUp(self):
        self.report = build_report(FakeClient(), "octo", now=NOW)

    def test_render_contains_key_sections(self):
        cfg = ProfileConfig(tagline="Backend engineer", links={"LinkedIn": "https://li/x"}, skills=["Python"])
        md = render_readme(self.report, cfg)
        for needle in ["# Hi, I'm Octo Cat", "**Backend engineer**", "[LinkedIn](https://li/x)", "`Python`",
                       "Featured projects", "[great-api]", "Merged PRs in other projects", "| 7 |",
                       "Pushed 3 commits to [octo/great-api]", "Merged a pull request in [django/django]",
                       "last updated 2026-11-26"]:
            self.assertIn(needle, md)
        self.assertNotIn("WatchEvent", md)

    def test_render_is_deterministic(self):
        self.assertEqual(render_readme(self.report), render_readme(self.report))

    def test_featured_and_hide_respected(self):
        s = select_showcase(self.report, ProfileConfig(hide=["great-api"]))
        self.assertNotIn("great-api", [x.repo.name for x in s])
        s = select_showcase(self.report, ProfileConfig(featured=["octo"]))
        self.assertEqual(s[0].repo.name, "octo")

    def test_pipes_in_description_escaped(self):
        self.report.repos[0].repo.description = "a | b"
        self.assertIn("a \\| b", render_readme(self.report))


class UpdaterTests(unittest.TestCase):
    def test_creates_then_skips_when_unchanged_then_updates(self):
        c = FakeClient()
        self.assertTrue(push_readme(c, "octo", "v1"))
        self.assertIsNone(c.puts[0][3])                 # no sha on create
        self.assertFalse(push_readme(c, "octo", "v1"))  # identical -> no commit
        self.assertTrue(push_readme(c, "octo", "v2"))
        self.assertEqual(c.puts[1][3], "newsha")        # sha passed on update
        self.assertEqual(len(c.puts), 2)
