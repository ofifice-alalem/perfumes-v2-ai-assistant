from dataclasses import dataclass, field
from typing import Any, Callable


class ClarificationNeeded(Exception):
    """Raised when the assistant should ask the user for clarification (HTTP 200)."""

    def __init__(self, message: str, suggested_name: str | None = None):
        super().__init__(message)
        self.suggested_name = suggested_name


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


@dataclass(frozen=True)
class DomainDefinition:
    """Manifest describing a business domain and its tools for two-stage routing."""

    name: str
    description: str
    tools: tuple[ToolDefinition, ...]
    keywords: tuple[str, ...] = field(default_factory=tuple)
    default_tool: str | None = None
    priority: int = 0

    def summary(self) -> dict[str, Any]:
        return {
            "domain": self.name,
            "description": self.description,
            "keywords": list(self.keywords),
            "tools": [
                {
                    "name": t.name,
                    "description": t.schema.get("function", {}).get("description", ""),
                    "parameters": sorted(t.allowed_params),
                }
                for t in self.tools
            ],
        }
