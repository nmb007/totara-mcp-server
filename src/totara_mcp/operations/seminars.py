"""Seminar (facetoface) tools."""

from __future__ import annotations

from typing import Any

from fastmcp import FastMCP

from totara_mcp.graphql import TotaraGraphQLClient
from totara_mcp.refs import course_reference

LIST_SEMINARS_QUERY = """
query mod_facetoface_seminars_in_course(
  $course: core_course_course_reference!
  $query: mod_facetoface_seminars_in_course_query
) {
  mod_facetoface_seminars_in_course(course: $course, query: $query) {
    items {
      id
      name
      shortname
    }
    total
  }
}
""".strip()


def register(mcp: FastMCP, client: TotaraGraphQLClient) -> None:
    """Register seminar tools."""

    @mcp.tool
    def totara_list_seminars(
        course_id: str | int | None = None,
        course_shortname: str | None = None,
        course_idnumber: str | None = None,
        since_timemodified: str | None = None,
    ) -> dict[str, Any]:
        """List seminars in a course via mod_facetoface_seminars_in_course.

        Provide exactly one course identifier. This operation has no cursor;
        results are returned as a single page with a total count.

        Args:
            course_id: Course database id.
            course_shortname: Course shortname.
            course_idnumber: Course idnumber.
            since_timemodified: Optional filter (unix timestamp, numeric string,
                or ISO-8601 date).
        """
        variables: dict[str, Any] = {
            "course": course_reference(
                course_id=course_id,
                course_shortname=course_shortname,
                course_idnumber=course_idnumber,
            ),
        }
        if since_timemodified is not None:
            variables["query"] = {
                "filters": {"since_timemodified": since_timemodified},
            }
        data = client.execute(LIST_SEMINARS_QUERY, variables)
        result = data["mod_facetoface_seminars_in_course"]
        items = [
            {
                "id": item.get("id"),
                "name": item.get("name"),
                "shortname": item.get("shortname"),
            }
            for item in result.get("items") or []
        ]
        return {
            "items": items,
            "total": result.get("total"),
        }
