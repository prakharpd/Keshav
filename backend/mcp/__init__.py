"""MCP-pattern tool router for the local desktop agent."""

from backend.mcp.mcp_server import dispatch, list_tool_names, tools_prompt

__all__ = ["dispatch", "list_tool_names", "tools_prompt"]
