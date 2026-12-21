import unittest

from workflow_tracker import TaskError, TrackerService


class TestService(unittest.TestCase):
    def setUp(self):
        self.svc = TrackerService()
        self.svc.create_task("T-1", "Setup repo", priority=3, due_day=10, tags=["infra"])
        self.svc.create_task("T-2", "Write tests", priority=4, due_day=9, depends_on=["T-1"])

    def test_lifecycle_and_dependencies(self):
        self.svc.assign_task("T-1", "Alice")
        self.assertEqual(self.svc.tasks["T-1"].assignee, "Alice")

        self.svc.transition("T-1", "in_progress")
        self.svc.transition("T-1", "done")
        self.svc.transition("T-2", "in_progress")
        self.svc.transition("T-2", "done")
        self.assertEqual(self.svc.tasks["T-2"].status, "done")

    def test_bulk_complete_unblocked(self):
        self.svc.transition("T-1", "in_progress")
        count = self.svc.bulk_complete_unblocked(["T-1", "T-2"])
        self.assertEqual(count, 1)
        self.assertEqual(self.svc.tasks["T-1"].status, "done")
        self.assertEqual(self.svc.tasks["T-2"].status, "todo")

    def test_service_errors(self):
        with self.assertRaises(TaskError):
            self.svc.create_task("T-1", "Dup")
        with self.assertRaises(TaskError):
            self.svc.create_task("T-3", "Self", depends_on=["T-3"])
        with self.assertRaises(TaskError):
            self.svc.create_task("T-3", "Missing", depends_on=["NOPE"])
        with self.assertRaises(TaskError):
            self.svc.assign_task("T-1", "   ")
        with self.assertRaises(TaskError):
            self.svc.transition("T-2", "in_progress")
            self.svc.transition("T-2", "done")


if __name__ == "__main__":
    unittest.main()
