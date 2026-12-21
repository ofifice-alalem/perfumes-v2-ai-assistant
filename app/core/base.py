from dataclasses import dataclass, field
from typing import Any, Callable


class ClarificationNeeded(Exception):
    """Raised when the assistant should ask the user for clarification (HTTP 200)."""


@dataclass(frozen=True)
class ToolDefinition:
    """Self-contained definition for a single query tool inside a domain."""

    name: str
    domain: str
    schema: dict[str, Any]
    allowed_params: frozenset[str]
    handler: Callable[[dict[str, Any], str], Any]
    formatter: Callable[[Any, dict[str, Any]], str]
    keywords: tuple[str, ...] = field(default_factory=tuple)
    priority: int = 0
