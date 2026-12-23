"""Program and certification list, lookup, and group tools."""

from __future__ import annotations

from typing import Any

from fastmcp import FastMCP

from totara_mcp.graphql import TotaraGraphQLClient
from totara_mcp.refs import (
    id_or_idnumber_reference,
    optional_id_or_idnumber_reference,
    page_result,
    pageable_query,
)

LIST_PROGRAMS_QUERY = """
query totara_program_programs_v2($query: totara_program_programs_query) {
  totara_program_programs_v2(query: $query) {
    items {
      id
      fullname
      shortname
      idnumber
      visible
    }
    total
    next_cursor
  }
}
""".strip()

GET_PROGRAM_QUERY = """
query totara_program_program_v2(
  $reference: totara_program_program_reference!
) {
  totara_program_program_v2(reference: $reference) {
    found
    program {
      id
      fullname
      shortname
      idnumber
      visible
    }
  }
}
""".strip()

LIST_PROGRAM_GROUPS_QUERY = """
query totara_program_groups($query: totara_program_groups_query) {
  totara_program_groups(query: $query) {
    items {
      id
      name
      can_self_enrol
      can_self_unenrol
    }
    total
    next_cursor
  }
}
""".strip()

LIST_CERTIFICATIONS_QUERY = """
query totara_certification_certifications_v2(
  $query: totara_certification_certifications_query
) {
  totara_certification_certifications_v2(query: $query) {
    items {
      id
      fullname
      shortname
      idnumber
      visible
    }
    total
    next_cursor
  }
}
""".strip()

GET_CERTIFICATION_QUERY = """
query totara_certification_certification_v2(
  $reference: totara_certification_certification_reference!
) {
  totara_certification_certification_v2(reference: $reference) {
    found
    certification {
      id
      fullname
      shortname
      idnumber
      visible
    }
  }
}
""".strip()

LIST_CERTIFICATION_GROUPS_QUERY = """
query totara_certification_groups($query: totara_certification_groups_query) {
  totara_certification_groups(query: $query) {
    items {
      id
      name
      can_self_enrol
      can_self_unenrol
    }
    total
    next_cursor
  }
}
""".strip()


def _map_learning_item(item: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": item.get("id"),
        "fullname": item.get("fullname"),
        "shortname": item.get("shortname"),
        "idnumber": item.get("idnumber"),
        "visible": item.get("visible"),
    }


def _map_group(item: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": item.get("id"),
        "name": item.get("name"),
        "can_self_enrol": item.get("can_self_enrol"),
        "can_self_unenrol": item.get("can_self_unenrol"),
    }


def register(mcp: FastMCP, client: TotaraGraphQLClient) -> None:
    """Register program and certification tools."""

    @mcp.tool
    def totara_list_programs(
        limit: int = 20,
        cursor: str | None = None,
        since_timemodified: str | None = None,
    ) -> dict[str, Any]:
        """List programs from Totara via totara_program_programs_v2.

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
        data = client.execute(LIST_PROGRAMS_QUERY, {"query": query})
        return page_result(
            data["totara_program_programs_v2"],
            map_item=_map_learning_item,
        )

    @mcp.tool
    def totara_get_program(
        program_id: str | int | None = None,
        program_idnumber: str | None = None,
    ) -> dict[str, Any]:
        """Get one program via totara_program_program_v2.

        Provide exactly one of program_id or program_idnumber.
        Returns found=false and program=null when Totara has no match.

        Args:
            program_id: Program database id.
            program_idnumber: Program idnumber.
        """
        reference = id_or_idnumber_reference(
            label="program",
            record_id=program_id,
            idnumber=program_idnumber,
        )
        data = client.execute(GET_PROGRAM_QUERY, {"reference": reference})
        result = data["totara_program_program_v2"]
        program = result.get("program")
        return {
            "found": result.get("found"),
            "program": (
                _map_learning_item(program) if program is not None else None
            ),
        }

    @mcp.tool
    def totara_list_program_groups(
        limit: int = 20,
        cursor: str | None = None,
        program_id: str | int | None = None,
        program_idnumber: str | None = None,
    ) -> dict[str, Any]:
        """List program assignment groups via totara_program_groups.

        Optionally filter to one program with exactly one of program_id or
        program_idnumber. Use the returned group id for later enrol tools.

        Args:
            limit: Page size (default 20).
            cursor: Opaque next_cursor from a previous page.
            program_id: Optional program database id.
            program_idnumber: Optional program idnumber.
        """
        filters: dict[str, Any] = {}
        program_ref = optional_id_or_idnumber_reference(
            label="program",
            record_id=program_id,
            idnumber=program_idnumber,
        )
        if program_ref is not None:
            filters["program"] = program_ref
        query = pageable_query(
            limit=limit,
            cursor=cursor,
            filters=filters or None,
        )
        data = client.execute(LIST_PROGRAM_GROUPS_QUERY, {"query": query})
        return page_result(
            data["totara_program_groups"],
            map_item=_map_group,
        )

    @mcp.tool
    def totara_list_certifications(
        limit: int = 20,
        cursor: str | None = None,
        since_timemodified: str | None = None,
    ) -> dict[str, Any]:
        """List certifications from Totara via totara_certification_certifications_v2.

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
        data = client.execute(LIST_CERTIFICATIONS_QUERY, {"query": query})
        return page_result(
            data["totara_certification_certifications_v2"],
            map_item=_map_learning_item,
        )

    @mcp.tool
    def totara_get_certification(
        certification_id: str | int | None = None,
        certification_idnumber: str | None = None,
    ) -> dict[str, Any]:
        """Get one certification via totara_certification_certification_v2.

        Provide exactly one of certification_id or certification_idnumber.
        Returns found=false and certification=null when Totara has no match.

        Args:
            certification_id: Certification database id.
            certification_idnumber: Certification idnumber.
        """
        reference = id_or_idnumber_reference(
            label="certification",
            record_id=certification_id,
            idnumber=certification_idnumber,
        )
        data = client.execute(GET_CERTIFICATION_QUERY, {"reference": reference})
        result = data["totara_certification_certification_v2"]
        certification = result.get("certification")
        return {
            "found": result.get("found"),
            "certification": (
                _map_learning_item(certification)
                if certification is not None
                else None
            ),
        }

    @mcp.tool
    def totara_list_certification_groups(
        limit: int = 20,
        cursor: str | None = None,
        certification_id: str | int | None = None,
        certification_idnumber: str | None = None,
    ) -> dict[str, Any]:
        """List certification assignment groups via totara_certification_groups.

        Optionally filter to one certification with exactly one of
        certification_id or certification_idnumber. Use the returned group id
        for later enrol tools.

        Args:
            limit: Page size (default 20).
            cursor: Opaque next_cursor from a previous page.
            certification_id: Optional certification database id.
            certification_idnumber: Optional certification idnumber.
        """
        filters: dict[str, Any] = {}
        certification_ref = optional_id_or_idnumber_reference(
            label="certification",
            record_id=certification_id,
            idnumber=certification_idnumber,
        )
        if certification_ref is not None:
            filters["certification"] = certification_ref
        query = pageable_query(
            limit=limit,
            cursor=cursor,
            filters=filters or None,
        )
        data = client.execute(LIST_CERTIFICATION_GROUPS_QUERY, {"query": query})
        return page_result(
            data["totara_certification_groups"],
            map_item=_map_group,
        )
