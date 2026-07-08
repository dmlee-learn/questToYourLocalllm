from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Iterable


class Priority(str, Enum):
    MUST = "Must"
    SHOULD = "Should"
    COULD = "Could"


class Category(str, Enum):
    FUNCTIONAL = "Functional"
    NON_FUNCTIONAL = "Non-functional"
    UX = "UX"
    INTEGRATION = "Integration"
    RISK = "Risk"


@dataclass(slots=True)
class SearchResult:
    title: str
    url: str
    snippet: str


@dataclass(slots=True)
class Persona:
    name: str
    role: str
    focus: str


@dataclass(slots=True)
class WorkMode:
    key: str
    name: str
    description: str
    prompt: str
    output_label: str


@dataclass(slots=True)
class Requirement:
    id: str
    title: str
    description: str
    category: Category
    priority: Priority
    source_personas: list[str] = field(default_factory=list)
    rationale: str = ""
    accepted: bool = True


@dataclass(slots=True)
class ChatMessage:
    speaker: str
    content: str


def normalize_title(value: str) -> str:
    return " ".join(value.lower().strip().split())


def merge_requirements(requirements: Iterable[Requirement]) -> list[Requirement]:
    merged: dict[str, Requirement] = {}
    for item in requirements:
        key = normalize_title(item.title)
        if key not in merged:
            merged[key] = item
            continue

        current = merged[key]
        current.source_personas = sorted(set(current.source_personas + item.source_personas))
        if len(item.description) > len(current.description):
            current.description = item.description
        if not current.rationale and item.rationale:
            current.rationale = item.rationale
        current.priority = _highest_priority(current.priority, item.priority)

    output = list(merged.values())
    for index, item in enumerate(output, start=1):
        item.id = f"REQ-{index:03d}"
    return output


def _highest_priority(left: Priority, right: Priority) -> Priority:
    order = {Priority.MUST: 0, Priority.SHOULD: 1, Priority.COULD: 2}
    return left if order[left] <= order[right] else right
