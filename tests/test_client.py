import unittest
from profile_automator.github_client import GitHubClient, GitHubError, NotFound
from tests.fakes import make_transport, b64


class ClientTests(unittest.TestCase):
    def test_pagination_follows_link_header(self):
        t = make_transport([
            ("page=2", [(200, {}, [{"name": "c"}])]),
            ("/users/o/repos", [(200, {"Link": '<https://api.github.com/users/o/repos?page=2>; rel="next"'},
                                 [{"name": "a"}, {"name": "b"}])]),
        ])
        c = GitHubClient(transport=t)
        self.assertEqual([r["name"] for r in c.list_repos("o")], ["a", "b", "c"])

    def test_retries_on_5xx_then_succeeds(self):
        sleeps = []
        t = make_transport([("/users/o", [(502, {}, {}), (200, {}, {"login": "o"})])])
        c = GitHubClient(transport=t, sleep=sleeps.append)
        self.assertEqual(c.get_user("o")["login"], "o")
        self.assertEqual(sleeps, [1])

    def test_rate_limit_waits_then_retries(self):
        sleeps = []
        t = make_transport([("/users/o", [(403, {"x-ratelimit-remaining": "0", "retry-after": "3"}, {}),
                                          (200, {}, {"login": "o"})])])
        c = GitHubClient(transport=t, sleep=sleeps.append)
        self.assertEqual(c.get_user("o")["login"], "o")
        self.assertEqual(sleeps, [3.0])

    def test_rate_limit_too_long_raises(self):
        t = make_transport([("/users/o", [(429, {"retry-after": "9999"}, {})])])
        with self.assertRaises(GitHubError):
            GitHubClient(transport=t, sleep=lambda s: None).get_user("o")

    def test_404_raises_notfound(self):
        with self.assertRaises(NotFound):
            GitHubClient(transport=make_transport([])).get_user("ghost")

    def test_get_file_decodes_and_returns_sha(self):
        t = make_transport([("contents/README.md", [(200, {}, {"content": b64("hello"), "sha": "abc"})])])
        self.assertEqual(GitHubClient(transport=t).get_file("o/o", "README.md"), ("hello", "abc"))

    def test_get_file_missing_returns_none(self):
        self.assertIsNone(GitHubClient(transport=make_transport([])).get_file("o/o", "README.md"))

    def test_token_sent_as_bearer(self):
        seen = {}
        def t(method, url, headers, body, timeout):
            seen.update(headers); return 200, {}, b"{}"
        GitHubClient(token="tok", transport=t).get_user("o")
        self.assertEqual(seen["Authorization"], "Bearer tok")
