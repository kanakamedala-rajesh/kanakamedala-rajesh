import unittest
from collections import Counter
from xml.etree import ElementTree

from scripts import refresh_profile as profile


class ProfileRenderTests(unittest.TestCase):
    def setUp(self):
        self.readme = (profile.ROOT / "README.md").read_text(encoding="utf-8")
        self.dates = {"SecureStorage": "2026-01-03", "verb-adventure": "2025-10-10"}
        self.data = (42, self.dates, Counter({"C++": 45, "TypeScript": 55}))

    def test_updates_only_marked_fields_and_is_idempotent(self):
        source = self.readme + "\nA personal note.\n"
        result, chart = profile.render(source, *self.data)
        self.assertIn("<!-- SecureStorage -->Jan 3, 2026<!-- end -->", result)
        self.assertIn("<!-- verb-adventure -->Oct 10, 2025<!-- end -->", result)
        self.assertIn("<!-- public_repos -->42<!-- end -->", result)
        self.assertIn("TypeScript 55.0%, C++ 45.0%", result)
        self.assertIn('https://rajesh.venkatasudha.com/#contact-terminal', result)
        self.assertTrue(result.endswith("A personal note.\n"))
        self.assertEqual(profile.render(result, *self.data), (result, chart))

    def test_damaged_markers_stop_refresh(self):
        for broken in ("", "<!-- SecureStorage --><!-- SecureStorage -->"):
            with self.assertRaises(ValueError):
                profile.render(self.readme.replace("<!-- SecureStorage -->", broken), *self.data)
        with self.assertRaises(ValueError):
            profile.render(self.readme.replace("<!-- end -->", "", 1), *self.data)

    def test_chart_groups_small_languages_and_escapes_labels(self):
        sizes = Counter({"B": 15, "C": 8, "D": 1, "E": 1, "A&B": 75})
        chart, alt = profile.language_chart(sizes)
        root = ElementTree.fromstring(chart)
        self.assertIn("A&B 75.0%, B 15.0%, C 8.0%, Other 2.0%", alt)
        self.assertEqual(root.findtext("{*}title"), alt)
        bars = root.findall(".//{*}g[@clip-path]/{*}rect")
        self.assertEqual([float(b.get("width").rstrip("%")) for b in bars], [75, 15, 8, 2])
