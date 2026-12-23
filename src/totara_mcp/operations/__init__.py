"""Domain modules that register Totara MCP tools."""

from __future__ import annotations

from fastmcp import FastMCP

from totara_mcp.graphql import TotaraGraphQLClient

from . import audiences as audiences_ops
from . import courses as courses_ops
from . import enrolment as enrolment_ops
from . import hierarchy as hierarchy_ops
from . import jobs as jobs_ops
from . import learning as learning_ops
from . import seminars as seminars_ops
from . import users as users_ops


def register_all(mcp: FastMCP, client: TotaraGraphQLClient) -> None:
    """Register every domain tool set on the FastMCP server."""
    courses_ops.register(mcp, client)
    users_ops.register(mcp, client)
    enrolment_ops.register(mcp, client)
    audiences_ops.register(mcp, client)
    jobs_ops.register(mcp, client)
    hierarchy_ops.register(mcp, client)
    learning_ops.register(mcp, client)
    seminars_ops.register(mcp, client)
