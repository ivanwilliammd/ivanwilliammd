#!/usr/bin/env python3
"""Guard tests for `.github/scripts/metrics.py` (stdlib unittest, no deps).

Run: python3 -m unittest discover -s tests -v

The README this script writes is public, so the rule under test is: a number or a
verdict that could not be measured must never be rendered as if it were measured.
"""
import importlib.util
import os
import unittest

SCRIPT = os.path.join(os.path.dirname(__file__), "..", ".github", "scripts", "metrics.py")


def load():
    spec = importlib.util.spec_from_file_location("profile_metrics", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


metrics = load()


def activity(**over):
    base = {
        "window": 30,
        "commits": 10,
        "prs": 2,
        "reviews": 1,
        "private": 3,
        "private_repos": 1,
        "private_commits": 4,
        "merged": 1,
        "active_days": 5,
        "repos": [{"name": "ivanwilliammd/x", "private": True, "commits": 4}],
        "touched": 1,
    }
    base.update(over)
    return base


class ServiceVerdict(unittest.TestCase):
    def test_no_answer_is_not_reported_as_down(self):
        block = metrics.render(activity(), [], [("Portfolio site", 0, 12_000)])
        self.assertIn("no answer", block)
        self.assertNotIn("| DOWN |", block)

    def test_http_error_keeps_its_code(self):
        block = metrics.render(activity(), [], [("Pay", 503, 300)])
        self.assertIn("| 503 |", block)

    def test_ok_for_2xx_and_3xx(self):
        block = metrics.render(activity(), [], [("IVAI", 200, 90), ("Link", 302, 40)])
        self.assertEqual(block.count("| OK |"), 2)


class CommitCounting(unittest.TestCase):
    def test_counted_zero_is_zero(self):
        metrics.api_response = lambda path: _Resp(b"[]", {})
        self.assertEqual(metrics.count_commits("o/r", "2026-01-01T00:00:00Z"), 0)

    def test_failed_count_is_not_a_zero(self):
        def boom(path):
            raise OSError("rate limited")

        metrics.api_response = boom
        self.assertIsNone(metrics.count_commits("o/r", "2026-01-01T00:00:00Z"))

    def test_page_count_comes_from_the_link_header(self):
        body = b'[{"sha": "a"}]'
        metrics.api_response = lambda path: _Resp(body, {"Link": '<https://api.github.com/x?page=7>; rel="last"'})
        self.assertEqual(metrics.count_commits("o/r", "2026-01-01T00:00:00Z"), 7)


class RenderHonesty(unittest.TestCase):
    def test_unmeasured_repositories_are_named(self):
        block = metrics.render(activity(unmeasured=2), [], [])
        self.assertIn("2 repositories could not be counted", block)

    def test_no_such_line_when_everything_was_counted(self):
        block = metrics.render(activity(unmeasured=0), [], [])
        self.assertNotIn("could not be counted", block)

    def test_merged_na_when_search_was_blocked(self):
        block = metrics.render(activity(merged=-1), [], [])
        self.assertIn("| Pull requests merged | **n/a** |", block)


class _Resp:
    """Minimal stand-in for the urlopen response used by `count_commits`."""

    def __init__(self, body, headers):
        self._body = body
        self.headers = headers

    def read(self):
        return self._body

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


if __name__ == "__main__":
    unittest.main()
