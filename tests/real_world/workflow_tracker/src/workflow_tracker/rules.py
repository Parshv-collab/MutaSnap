"""Business rules for task transitions, urgency, and dependency checks."""
from typing import Dict, List

from workflow_tracker.models import Task
from workflow_tracker.utils import days_until_due

ALLOWED_TRANSITIONS: Dict[str, tuple] = {
    "todo": ("in_progress", "blocked"),
    "in_progress": ("blocked", "done", "todo"),
    "blocked": ("todo", "in_progress"),
    "done": ("todo",),
}


def can_transition(current: str, target: str) -> bool:
    if current == target:
        return False
    return target in ALLOWED_TRANSITIONS.get(current, ())


def dependencies_met(task: Task, all_tasks: Dict[str, Task]) -> bool:
    for dep_id in task.depends_on:
        dep = all_tasks.get(dep_id)
        if dep is None or dep.status != "done":
            return False
    return True


def compute_urgency_score(task: Task, current_day: int) -> int:
    if task.status == "done":
        return 0
    score = task.priority * 10
    if task.status == "blocked":
        score -= 5
    delta = days_until_due(task.due_day, current_day)
    if delta is not None:
        if delta < 0:
            score += 30
        elif delta <= 2:
            score += 15
    return score


def filter_actionable(tasks: List[Task], all_tasks: Dict[str, Task]) -> List[Task]:
    actionable = []
    for task in tasks:
        if task.status in ("todo", "in_progress") and dependencies_met(task, all_tasks):
            actionable.append(task)
    return actionable
