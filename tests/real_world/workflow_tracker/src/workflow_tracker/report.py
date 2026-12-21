"""Board summary and reporting helpers."""
from typing import Dict, List

from workflow_tracker.models import Task
from workflow_tracker.rules import compute_urgency_score
from workflow_tracker.utils import days_until_due


def build_summary(tasks: Dict[str, Task], current_day: int) -> Dict[str, int]:
    counts: Dict[str, int] = {
        "total": len(tasks),
        "todo": 0,
        "in_progress": 0,
        "blocked": 0,
        "done": 0,
        "overdue": 0,
    }
    for task in tasks.values():
        counts[task.status] += 1
        delta = days_until_due(task.due_day, current_day)
        if task.status != "done" and delta is not None and delta < 0:
            counts["overdue"] += 1
    return counts


def format_board_text(tasks: Dict[str, Task], current_day: int) -> str:
    ranked: List[Task] = sorted(
        tasks.values(),
        key=lambda t: (-compute_urgency_score(t, current_day), t.task_id),
    )
    lines = []
    for task in ranked:
        score = compute_urgency_score(task, current_day)
        who = task.assignee or "unassigned"
        lines.append(f"[{task.status}] {task.task_id}: {task.title} ({who}, score={score})")
    return "\n".join(lines)


def overdue_ids(tasks: Dict[str, Task], current_day: int) -> List[str]:
    result = []
    for task in tasks.values():
        delta = days_until_due(task.due_day, current_day)
        if task.status != "done" and delta is not None and delta < 0:
            result.append(task.task_id)
    return sorted(result)
