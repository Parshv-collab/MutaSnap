import unittest

from workflow_tracker.models import Task
from workflow_tracker.rules import can_transition, compute_urgency_score, dependencies_met, filter_actionable


class TestRules(unittest.TestCase):
    def test_can_transition(self):
        self.assertTrue(can_transition("todo", "in_progress"))
        self.assertFalse(can_transition("todo", "done"))
        self.assertFalse(can_transition("todo", "todo"))

    def test_dependencies_and_actionable(self):
        t1 = Task("T-1", "Base", status="done")
        t2 = Task("T-2", "Child", status="todo", depends_on=["T-1"])
        t3 = Task("T-3", "Blocked", status="todo", depends_on=["T-2"])
        tasks = {"T-1": t1, "T-2": t2, "T-3": t3}
        self.assertTrue(dependencies_met(t2, tasks))
        self.assertFalse(dependencies_met(t3, tasks))
        self.assertEqual([t.task_id for t in filter_actionable([t1, t2, t3], tasks)], ["T-2"])

    def test_compute_urgency_score(self):
        done = Task("D", "Done", priority=5, status="done", due_day=1)
        self.assertEqual(compute_urgency_score(done, 10), 0)

        overdue = Task("O", "Overdue", priority=3, status="todo", due_day=8)
        self.assertEqual(compute_urgency_score(overdue, 10), 60)

        soon = Task("S", "Soon", priority=2, status="blocked", due_day=12)
        self.assertEqual(compute_urgency_score(soon, 10), 30)


if __name__ == "__main__":
    unittest.main()
