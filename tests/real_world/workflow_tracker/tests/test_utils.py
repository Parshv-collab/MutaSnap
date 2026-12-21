import unittest

from workflow_tracker.utils import clamp_priority, days_until_due, normalize_tag, parse_tags


class TestUtils(unittest.TestCase):
    def test_normalize_and_parse_tags(self):
        self.assertEqual(normalize_tag(" High Priority "), "high-priority")
        tags = parse_tags(["Bug", " bug ", "", "Backend", "API", "UI", "Docs", "Extra"], limit=5)
        self.assertEqual(tags, ["bug", "backend", "api", "ui", "docs"])

    def test_clamp_priority(self):
        self.assertEqual(clamp_priority(0), 1)
        self.assertEqual(clamp_priority(3), 3)
        self.assertEqual(clamp_priority(9), 5)

    def test_days_until_due(self):
        self.assertIsNone(days_until_due(None, 10))
        self.assertEqual(days_until_due(12, 10), 2)
        self.assertEqual(days_until_due(8, 10), -2)


if __name__ == "__main__":
    unittest.main()
