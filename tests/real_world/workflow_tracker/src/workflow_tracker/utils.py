"""Shared string and numeric helpers for workflow_tracker."""
from typing import Iterable, List, Optional

from workflow_tracker import DEFAULT_MAX_TAGS


def normalize_tag(raw: str) -> str:
    cleaned = raw.strip().lower().replace(" ", "-")
    return cleaned


def parse_tags(tags: Iterable[str], limit: int = DEFAULT_MAX_TAGS) -> List[str]:
    seen = set()
    result: List[str] = []
    for raw in tags:
        tag = normalize_tag(raw)
        if not tag or tag in seen:
            continue
        seen.add(tag)
        result.append(tag)
        if len(result) >= limit:
            break
    return result


def clamp_priority(value: int) -> int:
    if value < 1:
        return 1
    if value > 5:
        return 5
    return value


def days_until_due(due_day: Optional[int], current_day: int) -> Optional[int]:
    if due_day is None:
        return None
    return due_day - current_day
