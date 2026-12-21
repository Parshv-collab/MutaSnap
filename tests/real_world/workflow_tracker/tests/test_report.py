import unittest

from workflow_tracker import TrackerService, build_summary, format_board_text


class TestReport(unittest.TestCase):
    def test_summary_and_format_board_text(self):
        svc = TrackerService()
        svc.create_task("T-1", "Fix login", priority=4, due_day=5)
        svc.create_task("T-2", "Docs", priority=1, due_day=20)
        svc.assign_task("T-1", "Bob")
        svc.transition("T-1", "in_progress")

        summary = build_summary(svc.tasks, current_day=10)
        self.assertEqual(summary["total"], 2)
        self.assertEqual(summary["in_progress"], 1)
        self.assertEqual(summary["todo"], 1)
        self.assertEqual(summary["overdue"], 1)

        text = format_board_text(svc.tasks, current_day=10)
        lines = text.splitlines()
        self.assertEqual(len(lines), 2)
        self.assertIn("T-1: Fix login (Bob, score=70)", lines[0])
        self.assertIn("T-2: Docs (unassigned, score=10)", lines[1])

    # Note: overdue_ids() in report.py is intentionally untested to demonstrate uncovered lines.


if __name__ == "__main__":
    unittest.main()
