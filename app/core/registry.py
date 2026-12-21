import importlib
import pkgutil

import app.domains as domains_pkg
from app.core.base import DomainDefinition, ToolDefinition


_DOMAINS: dict[str, DomainDefinition] | None = None
_TOOLS: dict[str, ToolDefinition] | None = None


def discover_domains(force_reload: bool = False) -> dict[str, DomainDefinition]:
    """Auto-discover DOMAIN manifests from every package inside app/domains/."""
    global _DOMAINS, _TOOLS
    if _DOMAINS is not None and not force_reload:
        return _DOMAINS

    domains: dict[str, DomainDefinition] = {}
    tools: dict[str, ToolDefinition] = {}

    for module_info in pkgutil.iter_modules(domains_pkg.__path__):
        if not module_info.ispkg or module_info.name.startswith("_"):
            continue
        domain_module = importlib.import_module(f"app.domains.{module_info.name}")
        domain_def = getattr(domain_module, "DOMAIN", None)

        if domain_def is not None:
            if domain_def.name in domains:
                raise ValueError(f"Duplicate domain registered: {domain_def.name}")
            domains[domain_def.name] = domain_def
            domain_tools = domain_def.tools
        else:
            domain_tools = getattr(domain_module, "TOOLS", ())

        for tool in domain_tools:
            if tool.name in tools:
                raise ValueError(f"Duplicate tool name registered: {tool.name}")
            tools[tool.name] = tool

    _DOMAINS = domains
    _TOOLS = tools
    return domains


def discover_tools(force_reload: bool = False) -> dict[str, ToolDefinition]:
    if _TOOLS is None or force_reload:
        discover_domains(force_reload=force_reload)
    return _TOOLS or {}


def get_tool(name: str) -> ToolDefinition:
    tools = discover_tools()
    if name not in tools:
        raise ValueError(f"Unknown tool: {name}")
    return tools[name]


def list_domains() -> list[dict]:
    return [d.summary() for d in discover_domains().values()]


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
