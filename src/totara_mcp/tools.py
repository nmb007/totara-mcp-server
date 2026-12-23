"""MCP tool registration entry for Totara external GraphQL."""

from __future__ import annotations

from fastmcp import FastMCP

from totara_mcp.graphql import TotaraGraphQLClient
from totara_mcp.operations import register_all


def register_tools(mcp: FastMCP, client: TotaraGraphQLClient) -> None:
    """Attach every Totara MCP tool to a FastMCP server."""
    register_all(mcp, client)
