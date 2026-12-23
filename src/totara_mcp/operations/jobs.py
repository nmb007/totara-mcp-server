"""Job assignment list and lookup tools."""

from __future__ import annotations

from typing import Any

from fastmcp import FastMCP

from totara_mcp.graphql import TotaraGraphQLClient
from totara_mcp.refs import (
    as_id_string,
    exactly_one,
    page_result,
    pageable_query,
    user_reference,
)

LIST_JOB_ASSIGNMENTS_QUERY = """
query totara_job_job_assignments($query: totara_job_job_assignments_query) {
  totara_job_job_assignments(query: $query) {
    items {
      id
      idnumber
      fullname
      shortname
      startdate
      enddate
      user {
        id
        username
        idnumber
      }
      position {
        id
        idnumber
        fullname
      }
      organisation {
        id
        idnumber
        fullname
      }
    }
    total
    next_cursor
  }
}
""".strip()

GET_JOB_ASSIGNMENT_QUERY = """
query totara_job_job_assignment(
  $target_job: totara_job_job_assignment_reference!
) {
  totara_job_job_assignment(target_job: $target_job) {
    found
    job_assignment {
      id
      idnumber
      fullname
      shortname
      startdate
      enddate
      user {
        id
        username
        idnumber
      }
      position {
        id
        idnumber
        fullname
      }
      organisation {
        id
        idnumber
        fullname
      }
    }
  }
}
""".strip()


def _short_related(record: dict[str, Any] | None) -> dict[str, Any] | None:
    if record is None:
        return None
    return {
        "id": record.get("id"),
        "idnumber": record.get("idnumber"),
        "fullname": record.get("fullname"),
    }


def _short_job_user(user: dict[str, Any] | None) -> dict[str, Any] | None:
    if user is None:
        return None
    return {
        "id": user.get("id"),
        "username": user.get("username"),
        "idnumber": user.get("idnumber"),
    }


def _map_job(item: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": item.get("id"),
        "idnumber": item.get("idnumber"),
        "fullname": item.get("fullname"),
        "shortname": item.get("shortname"),
        "startdate": item.get("startdate"),
        "enddate": item.get("enddate"),
        "user": _short_job_user(item.get("user")),
        "position": _short_related(item.get("position")),
        "organisation": _short_related(item.get("organisation")),
    }


def _job_reference(
    *,
    job_id: str | int | None,
    job_idnumber: str | None,
    user_id: str | int | None,
    user_username: str | None,
    user_idnumber: str | None,
    user_email: str | None,
) -> dict[str, Any]:
    """Exactly one of job_id, job_idnumber, or a single user identifier."""
    job_id_s = as_id_string(job_id)
    user_values = {
        "user_id": as_id_string(user_id),
        "user_username": user_username,
        "user_idnumber": user_idnumber,
        "user_email": user_email,
    }
    user_present = {k: v for k, v in user_values.items() if v is not None}
    selectors: dict[str, Any] = {
        "job_id": job_id_s,
        "job_idnumber": job_idnumber,
    }
    # Count a user identity as one selector when any user field is set.
    if user_present:
        selectors["user"] = user_present

    chosen = exactly_one(selectors, label="job assignment")
    if "job_id" in chosen:
        return {"id": chosen["job_id"]}
    if "job_idnumber" in chosen:
        return {"idnumber": chosen["job_idnumber"]}
    return {
        "user": user_reference(
            user_id=user_id,
            user_username=user_username,
            user_idnumber=user_idnumber,
            user_email=user_email,
        )
    }


def register(mcp: FastMCP, client: TotaraGraphQLClient) -> None:
    """Register job assignment tools."""

    @mcp.tool
    def totara_list_job_assignments(
        limit: int = 20,
        cursor: str | None = None,
        since_timemodified: str | None = None,
    ) -> dict[str, Any]:
        """List job assignments from Totara via totara_job_job_assignments.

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
        data = client.execute(LIST_JOB_ASSIGNMENTS_QUERY, {"query": query})
        return page_result(
            data["totara_job_job_assignments"],
            map_item=_map_job,
        )

    @mcp.tool
    def totara_get_job_assignment(
        job_id: str | int | None = None,
        job_idnumber: str | None = None,
        user_id: str | int | None = None,
        user_username: str | None = None,
        user_idnumber: str | None = None,
        user_email: str | None = None,
    ) -> dict[str, Any]:
        """Get one job assignment via totara_job_job_assignment.

        Provide exactly one of job_id, job_idnumber, or a single user
        identifier. Returns found=false and job_assignment=null when Totara
        has no match.

        Args:
            job_id: Job assignment database id.
            job_idnumber: Job assignment idnumber.
            user_id: User database id (lookup by user).
            user_username: Username (lookup by user).
            user_idnumber: User idnumber (lookup by user).
            user_email: User email (lookup by user).
        """
        target_job = _job_reference(
            job_id=job_id,
            job_idnumber=job_idnumber,
            user_id=user_id,
            user_username=user_username,
            user_idnumber=user_idnumber,
            user_email=user_email,
        )
        data = client.execute(
            GET_JOB_ASSIGNMENT_QUERY,
            {"target_job": target_job},
        )
        result = data["totara_job_job_assignment"]
        job = result.get("job_assignment")
        return {
            "found": result.get("found"),
            "job_assignment": _map_job(job) if job is not None else None,
        }
