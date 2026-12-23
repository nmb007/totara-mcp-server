"""Static audience (cohort) tools."""

from __future__ import annotations

from typing import Any

from fastmcp import FastMCP

from totara_mcp.graphql import TotaraGraphQLClient
from totara_mcp.refs import (
    id_or_idnumber_reference,
    page_result,
    pageable_query,
    short_user,
    user_reference,
)

LIST_AUDIENCES_QUERY = """
query core_cohort_static_cohorts($query: core_cohort_static_cohorts_query) {
  core_cohort_static_cohorts(query: $query) {
    items {
      id
      name
      idnumber
      active
      members_count
    }
    total
    next_cursor
  }
}
""".strip()

IS_AUDIENCE_MEMBER_QUERY = """
query core_cohort_is_user_member(
  $user: core_user_user_reference!
  $cohort: core_cohort_cohort_reference!
) {
  core_cohort_is_user_member(user: $user, cohort: $cohort) {
    user_is_member
  }
}
""".strip()

ADD_AUDIENCE_MEMBER_MUTATION = """
mutation core_cohort_add_cohort_member(
  $user: core_user_user_reference!
  $cohort: core_cohort_cohort_reference!
) {
  core_cohort_add_cohort_member(user: $user, cohort: $cohort) {
    success
    was_already_member
    user {
      id
      username
      idnumber
      email
    }
    cohort {
      id
      name
      idnumber
    }
  }
}
""".strip()


def _audience_reference(
    *,
    audience_id: str | int | None,
    audience_idnumber: str | None,
) -> dict[str, Any]:
    return id_or_idnumber_reference(
        label="audience",
        record_id=audience_id,
        idnumber=audience_idnumber,
    )


def register(mcp: FastMCP, client: TotaraGraphQLClient) -> None:
    """Register audience tools."""

    @mcp.tool
    def totara_list_audiences(
        limit: int = 20,
        cursor: str | None = None,
        since_timemodified: str | None = None,
    ) -> dict[str, Any]:
        """List static audiences from Totara via core_cohort_static_cohorts.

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
        # Totara names the filter object core_cohort_static_cohorts_filter
        # and nests it under filter (singular) on the query input.
        variables: dict[str, Any] = {
            "query": {
                "pagination": query["pagination"],
            }
        }
        if filters is not None:
            variables["query"]["filter"] = filters
        data = client.execute(LIST_AUDIENCES_QUERY, variables)
        return page_result(
            data["core_cohort_static_cohorts"],
            map_item=lambda item: {
                "id": item.get("id"),
                "name": item.get("name"),
                "idnumber": item.get("idnumber"),
                "active": item.get("active"),
                "members_count": item.get("members_count"),
            },
        )

    @mcp.tool
    def totara_is_audience_member(
        user_id: str | int | None = None,
        user_username: str | None = None,
        user_idnumber: str | None = None,
        user_email: str | None = None,
        audience_id: str | int | None = None,
        audience_idnumber: str | None = None,
    ) -> dict[str, Any]:
        """Check whether a user is in an audience via core_cohort_is_user_member.

        Provide exactly one user identifier and exactly one audience identifier.

        Args:
            user_id: User database id.
            user_username: Username.
            user_idnumber: User idnumber.
            user_email: User email.
            audience_id: Audience database id.
            audience_idnumber: Audience idnumber.
        """
        data = client.execute(
            IS_AUDIENCE_MEMBER_QUERY,
            {
                "user": user_reference(
                    user_id=user_id,
                    user_username=user_username,
                    user_idnumber=user_idnumber,
                    user_email=user_email,
                ),
                "cohort": _audience_reference(
                    audience_id=audience_id,
                    audience_idnumber=audience_idnumber,
                ),
            },
        )
        result = data["core_cohort_is_user_member"]
        return {"user_is_member": result.get("user_is_member")}

    @mcp.tool
    def totara_add_audience_member(
        user_id: str | int | None = None,
        user_username: str | None = None,
        user_idnumber: str | None = None,
        user_email: str | None = None,
        audience_id: str | int | None = None,
        audience_idnumber: str | None = None,
    ) -> dict[str, Any]:
        """Add a user to a static audience via core_cohort_add_cohort_member.

        Call only after the user asked to add the membership. Provide exactly
        one user identifier and exactly one audience identifier. Never invent
        identifiers.

        Args:
            user_id: User database id.
            user_username: Username.
            user_idnumber: User idnumber.
            user_email: User email.
            audience_id: Audience database id.
            audience_idnumber: Audience idnumber.
        """
        data = client.execute(
            ADD_AUDIENCE_MEMBER_MUTATION,
            {
                "user": user_reference(
                    user_id=user_id,
                    user_username=user_username,
                    user_idnumber=user_idnumber,
                    user_email=user_email,
                ),
                "cohort": _audience_reference(
                    audience_id=audience_id,
                    audience_idnumber=audience_idnumber,
                ),
            },
        )
        result = data["core_cohort_add_cohort_member"]
        user = result.get("user") or {}
        cohort = result.get("cohort") or {}
        return {
            "success": result.get("success"),
            "was_already_member": result.get("was_already_member"),
            "user": {
                "id": user.get("id"),
                "username": user.get("username"),
                "idnumber": user.get("idnumber"),
                "email": user.get("email"),
            },
            "audience": {
                "id": cohort.get("id"),
                "name": cohort.get("name"),
                "idnumber": cohort.get("idnumber"),
            },
        }
