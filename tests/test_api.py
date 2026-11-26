import unittest
try:
    from fastapi.testclient import TestClient
    from profile_automator.api import create_app
    HAVE = True
except ImportError:  # optional extra not installed
    HAVE = False
from tests.fakes import FakeClient


@unittest.skipUnless(HAVE, "install '.[api,dev]' to run API tests")
class ApiTests(unittest.TestCase):
    def setUp(self):
        self.c = TestClient(create_app(client_factory=FakeClient))

    def test_health(self):
        self.assertEqual(self.c.get("/health").json()["status"], "ok")

    def test_report(self):
        r = self.c.get("/profiles/octo/report")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json()["user"]["login"], "octo")

    def test_readme_is_markdown(self):
        r = self.c.get("/profiles/octo/readme")
        self.assertIn("markdown", r.headers["content-type"])
        self.assertIn("# Hi, I'm", r.text)

    def test_unknown_user_404_and_bad_name_422(self):
        self.assertEqual(self.c.get("/profiles/ghost/report").status_code, 404)
        self.assertEqual(self.c.get("/profiles/-bad-/report").status_code, 422)
