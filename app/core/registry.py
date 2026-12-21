import importlib
import pkgutil

import app.domains as domains_pkg
from app.core.base import ToolDefinition


_REGISTRY: dict[str, ToolDefinition] | None = None


def discover_tools(force_reload: bool = False) -> dict[str, ToolDefinition]:
    """Auto-discover TOOLS list from every package inside app/domains/."""
    global _REGISTRY
    if _REGISTRY is not None and not force_reload:
        return _REGISTRY

    registry: dict[str, ToolDefinition] = {}

    for module_info in pkgutil.iter_modules(domains_pkg.__path__):
        if not module_info.ispkg or module_info.name.startswith("_"):
            continue
        domain_module = importlib.import_module(f"app.domains.{module_info.name}")
        tools = getattr(domain_module, "TOOLS", ())
        for tool in tools:
            if tool.name in registry:
                raise ValueError(f"Duplicate tool name registered: {tool.name}")
            registry[tool.name] = tool

    _REGISTRY = registry
    return registry


def get_tool(name: str) -> ToolDefinition:
    tools = discover_tools()
    if name not in tools:
        raise ValueError(f"Unknown tool: {name}")
    return tools[name]


def list_tools() -> list[dict]:
    return [
        {
            "name": t.name,
            "domain": t.domain,
            "description": t.schema.get("function", {}).get("description", ""),
            "parameters": sorted(t.allowed_params),
        }
        for t in discover_tools().values()
    ]
