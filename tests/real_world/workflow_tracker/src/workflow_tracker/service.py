"""Application service coordinating tasks, rules, and board state."""
from typing import Dict, Iterable, List, Optional

from workflow_tracker.models import Task, TaskError
from workflow_tracker.rules import can_transition, dependencies_met, filter_actionable
from workflow_tracker.utils import clamp_priority, parse_tags


class TrackerService:
    """In-memory project board manager."""

    def __init__(self) -> None:
        self.tasks: Dict[str, Task] = {}

    def create_task(
        self,
        task_id: str,
        title: str,
        priority: int = 2,
        due_day: Optional[int] = None,
        tags: Iterable[str] = (),
        depends_on: Iterable[str] = (),
    ) -> Task:
        if task_id in self.tasks:
            raise TaskError(f"Duplicate task_id: {task_id}")
        dep_list = list(depends_on)
        if task_id in dep_list:
            raise TaskError("Task cannot depend on itself.")
        for dep_id in dep_list:
            if dep_id not in self.tasks:
                raise TaskError(f"Unknown dependency: {dep_id}")

        task = Task(
            task_id=task_id,
            title=title,
            priority=clamp_priority(priority),
            due_day=due_day,
            tags=parse_tags(tags),
            depends_on=dep_list,
        )
        self.tasks[task_id] = task
        return task

    def assign_task(self, task_id: str, assignee: str) -> Task:
        task = self._get(task_id)
        cleaned = assignee.strip()
        if not cleaned:
            raise TaskError("Assignee cannot be blank.")
        task.assignee = cleaned
        return task

    def transition(self, task_id: str, target_status: str) -> Task:
        task = self._get(task_id)
        if not can_transition(task.status, target_status):
            raise TaskError(f"Cannot move {task.status} -> {target_status}")
        if target_status == "done" and not dependencies_met(task, self.tasks):
            raise TaskError("Cannot complete task with unfinished dependencies.")
        task.status = target_status
        return task

    def actionable_tasks(self) -> List[Task]:
        return filter_actionable(list(self.tasks.values()), self.tasks)

    def bulk_complete_unblocked(self, task_ids: Iterable[str]) -> int:
        completed = 0
        for tid in task_ids:
            task = self._get(tid)
            if task.status == "in_progress" and dependencies_met(task, self.tasks):
                task.status = "done"
                completed += 1
        return completed

    def _get(self, task_id: str) -> Task:
        if task_id not in self.tasks:
            raise TaskError(f"Task not found: {task_id}")
        return self.tasks[task_id]
