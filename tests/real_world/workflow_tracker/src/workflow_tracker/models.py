"""Domain models for workflow_tracker."""
from dataclasses import dataclass, field
from typing import List, Optional

from workflow_tracker import VALID_STATUSES


class TaskError(ValueError):
    """Raised when a task or board operation is invalid."""


@dataclass
class Task:
    task_id: str
    title: str
    priority: int = 2
    status: str = "todo"
    assignee: Optional[str] = None
    due_day: Optional[int] = None
    tags: List[str] = field(default_factory=list)
    depends_on: List[str] = field(default_factory=list)

    def __post_init__(self) -> None:
        if not self.task_id.strip():
            raise TaskError("Task ID cannot be empty.")
        if not self.title.strip():
            raise TaskError("Task title cannot be empty.")
        if self.status not in VALID_STATUSES:
            raise TaskError(f"Invalid status: {self.status}")
        if self.priority < 1 or self.priority > 5:
            raise TaskError("Priority must be between 1 and 5.")
