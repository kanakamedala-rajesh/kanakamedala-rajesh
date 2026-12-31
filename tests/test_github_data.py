import io
import json
import os
import unittest
from collections import Counter
from unittest.mock import patch

from scripts import refresh_profile as profile


class GitHubDataTests(unittest.TestCase):
    def setUp(self):
        owner = profile.OWNER
        self.user = {"login": owner, "public_repos": 10}
        self.repo = {"full_name": f"{owner}/SecureStorage", "visibility": "public",
                     "private": False, "pushed_at": "2026-12-12T03:55:12Z"}
        self.game = dict(self.repo, full_name=f"{owner}/verb-adventure",
                         pushed_at="2026-02-22T14:39:04Z")
        self.sizes = {"C++": 100, "Shell": 5}
        self.responses = [self.user, self.repo, self.sizes, self.game,
                          {"TypeScript": 90, "Shell": 2}]

    @patch.dict(os.environ, GITHUB_TOKEN="test-token")
    @patch.object(profile, "urlopen")
    def test_public_snapshot(self, fetch):
        fetch.side_effect = [io.BytesIO(json.dumps(d).encode()) for d in self.responses]
        count, dates, languages = profile.load_data()
        self.assertEqual(count, 10)
        self.assertEqual(dates, {"SecureStorage": "2026-12-12", "verb-adventure": "2026-02-22"})
        self.assertEqual(languages, Counter({"C++": 100, "Shell": 7, "TypeScript": 90}))
        self.assertIsInstance(languages, Counter)
        requests = [call.args[0] for call in fetch.call_args_list]
        base = "https://api.github.com"
        repos = f"{base}/repos/{profile.OWNER}"
        self.assertEqual([r.full_url for r in requests], [
            f"{base}/users/{profile.OWNER}",
            f"{repos}/SecureStorage", f"{repos}/SecureStorage/languages",
            f"{repos}/verb-adventure", f"{repos}/verb-adventure/languages",
        ])
        for request in requests:
            headers = {k.lower(): v for k, v in request.header_items()}
            self.assertEqual(headers["authorization"], "Bearer test-token")
            self.assertEqual(headers["accept"], "application/vnd.github+json")
            self.assertEqual(headers["x-github-api-version"], "2026-03-10")

    @patch.dict(os.environ, GITHUB_TOKEN="")
    @patch.object(profile, "urlopen", return_value=io.BytesIO(b"[]"))
    def test_unexpected_response_without_credentials(self, fetch):
        with self.assertRaises(ValueError):
            profile.load_data()
        self.assertFalse(fetch.call_args.args[0].has_header("Authorization"))

    def test_reject_incomplete_or_unrelated_data(self):
        for index, record in [
            (0, dict(self.user, public_repos=None)),
            (1, dict(self.repo, full_name="elsewhere/SecureStorage")),
            (1, dict(self.repo, private=True)),
            (1, dict(self.repo, visibility="internal")),
            (3, dict(self.game, pushed_at=None)),
            (4, {}), (4, {"C++": -1}), (4, {"C++": True}),
        ]:
            data = self.responses.copy()
            data[index] = record
            with self.subTest(record=record), patch.object(profile, "github", side_effect=data):
                with self.assertRaises(ValueError):
                    profile.load_data()
