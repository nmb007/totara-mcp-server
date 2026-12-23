"""Shared Totara GraphQL reference and pagination builders."""

from __future__ import annotations

from typing import Any


def as_id_string(value: str | int | None) -> str | None:
    """Normalize Totara reference ids so Inspector ints are accepted."""
    if value is None:
        return None
    return str(value)


def exactly_one(
    values: dict[str, Any],
    *,
    label: str,
) -> dict[str, Any]:
    """Keep only set identifiers and require exactly one."""
    present = {key: value for key, value in values.items() if value is not None}
    if len(present) != 1:
        names = ", ".join(values)
        raise ValueError(
            f"{label} must include exactly one of: {names}. "
            f"Got {len(present)} identifier(s)."
        )
    return present


def user_reference(
    *,
    user_id: str | int | None = None,
    user_username: str | None = None,
    user_idnumber: str | None = None,
    user_email: str | None = None,
) -> dict[str, Any]:
    """Build a core_user_user_reference with exactly one identifier."""
    return exactly_one(
        {
            "id": as_id_string(user_id),
            "username": user_username,
            "idnumber": user_idnumber,
            "email": user_email,
        },
        label="user",
    )


def course_reference(
    *,
    course_id: str | int | None = None,
    course_shortname: str | None = None,
    course_idnumber: str | None = None,
) -> dict[str, Any]:
    """Build a core_course_course_reference with exactly one identifier."""
    return exactly_one(
        {
            "id": as_id_string(course_id),
            "shortname": course_shortname,
            "idnumber": course_idnumber,
        },
        label="course",
    )


def id_or_idnumber_reference(
    *,
    label: str,
    record_id: str | int | None = None,
    idnumber: str | None = None,
) -> dict[str, Any]:
    """Build a Totara reference that accepts id or idnumber only."""
    return exactly_one(
        {
            "id": as_id_string(record_id),
            "idnumber": idnumber,
        },
        label=label,
    )


def optional_id_or_idnumber_reference(
    *,
    label: str,
    record_id: str | int | None = None,
    idnumber: str | None = None,
) -> dict[str, Any] | None:
    """Build an id/idnumber reference when either is set; otherwise None."""
    if record_id is None and idnumber is None:
        return None
    return id_or_idnumber_reference(
        label=label,
        record_id=record_id,
        idnumber=idnumber,
    )


def pagination_input(
    *,
    limit: int = 20,
    cursor: str | None = None,
) -> dict[str, Any]:
    """Build core_pagination_input. Omit cursor when absent."""
    pagination: dict[str, Any] = {"limit": limit}
    if cursor is not None:
        pagination["cursor"] = cursor
    return pagination


def pageable_query(
    *,
    limit: int = 20,
    cursor: str | None = None,
    filters: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Build a query object with pagination and optional filters."""
    query: dict[str, Any] = {"pagination": pagination_input(limit=limit, cursor=cursor)}
    if filters:
        query["filters"] = filters
    return query


def short_user(user: dict[str, Any] | None) -> dict[str, Any] | None:
    """Trim a user object to the MCP response fields."""
    if user is None:
        return None
    return {
        "id": user.get("id"),
        "username": user.get("username"),
        "email": user.get("email"),
        "firstname": user.get("firstname"),
        "lastname": user.get("lastname"),
        "idnumber": user.get("idnumber"),
        "suspended": user.get("suspended"),
    }


def short_course(course: dict[str, Any] | None) -> dict[str, Any] | None:
    """Trim a course object to the MCP response fields."""
    if course is None:
        return None
    return {
        "id": course.get("id"),
        "fullname": course.get("fullname"),
        "shortname": course.get("shortname"),
        "idnumber": course.get("idnumber"),
    }


def page_result(
    result: dict[str, Any],
    *,
    items_key: str = "items",
    map_item: Any = None,
) -> dict[str, Any]:
    """Normalize a pageable Totara result into {items, total, next_cursor}."""
    raw_items = result.get(items_key) or []
    if map_item is not None:
        items = [map_item(item) for item in raw_items]
    else:
        items = list(raw_items)
    return {
        "items": items,
        "total": result.get("total"),
        "next_cursor": result.get("next_cursor"),
    }
