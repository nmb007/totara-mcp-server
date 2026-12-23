"""Course list tools."""

from __future__ import annotations

from typing import Any

from fastmcp import FastMCP

from totara_mcp.graphql import TotaraGraphQLClient
from totara_mcp.refs import page_result, pageable_query

LIST_COURSES_QUERY = """
query core_course_courses($query: core_course_courses_query) {
  core_course_courses(query: $query) {
    items {
      id
      idnumber
      fullname
      shortname
    }
    total
    next_cursor
  }
}
""".strip()


def register(mcp: FastMCP, client: TotaraGraphQLClient) -> None:
    """Register course tools."""

    @mcp.tool
    def totara_list_courses(
        limit: int = 20,
        cursor: str | None = None,
        since_timemodified: str | None = None,
    ) -> dict[str, Any]:
        """List courses from Totara via core_course_courses.

        Args:
            limit: Page size (default 20).
            cursor: Opaque next_cursor from a previous page.
            since_timemodified: Optional filter (unix timestamp, numeric string,
                or ISO-8601 date).
        """
        filters: dict[str, Any] | None = None
        if since_timemodified is not None:
            filters = {"since_timemodified": since_timemodified}
        query = pageable_query(limit=limit, cursor=cursor, filters=filters)
        data = client.execute(LIST_COURSES_QUERY, {"query": query})
        return page_result(
            data["core_course_courses"],
            map_item=lambda item: {
                "id": item.get("id"),
                "fullname": item.get("fullname"),
                "shortname": item.get("shortname"),
                "idnumber": item.get("idnumber"),
            },
        )
