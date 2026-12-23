"""Organisation and position hierarchy tools."""

from __future__ import annotations

from typing import Any

from fastmcp import FastMCP

from totara_mcp.graphql import TotaraGraphQLClient
from totara_mcp.refs import id_or_idnumber_reference, page_result, pageable_query

LIST_ORGANISATIONS_QUERY = """
query hierarchy_organisation_organisations(
  $query: hierarchy_organisation_organisations_query
) {
  hierarchy_organisation_organisations(query: $query) {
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

GET_ORGANISATION_QUERY = """
query hierarchy_organisation_organisation(
  $reference: hierarchy_organisation_organisation_reference!
) {
  hierarchy_organisation_organisation(reference: $reference) {
    found
    organisation {
      id
      fullname
      shortname
      idnumber
      visible
    }
  }
}
""".strip()

LIST_POSITIONS_QUERY = """
query hierarchy_position_positions($query: hierarchy_position_positions_query) {
  hierarchy_position_positions(query: $query) {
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

GET_POSITION_QUERY = """
query hierarchy_position_position(
  $reference: hierarchy_position_position_reference!
) {
  hierarchy_position_position(reference: $reference) {
    found
    position {
      id
      fullname
      shortname
      idnumber
      visible
    }
  }
}
""".strip()


def _map_hierarchy_item(item: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": item.get("id"),
        "fullname": item.get("fullname"),
        "shortname": item.get("shortname"),
        "idnumber": item.get("idnumber"),
        "visible": item.get("visible"),
    }


def register(mcp: FastMCP, client: TotaraGraphQLClient) -> None:
    """Register organisation and position tools."""

    @mcp.tool
    def totara_list_organisations(
        limit: int = 20,
        cursor: str | None = None,
        name: str | None = None,
        since_timemodified: str | None = None,
    ) -> dict[str, Any]:
        """List organisations from Totara via hierarchy_organisation_organisations.

        Args:
            limit: Page size (default 20).
            cursor: Opaque next_cursor from a previous page.
            name: Optional name filter.
            since_timemodified: Optional filter (unix timestamp, numeric string,
                or ISO-8601 date).
        """
        filters: dict[str, Any] = {}
        if name is not None:
            filters["name"] = name
        if since_timemodified is not None:
            filters["since_timemodified"] = since_timemodified
        query = pageable_query(
            limit=limit,
            cursor=cursor,
            filters=filters or None,
        )
        data = client.execute(LIST_ORGANISATIONS_QUERY, {"query": query})
        return page_result(
            data["hierarchy_organisation_organisations"],
            map_item=_map_hierarchy_item,
        )

    @mcp.tool
    def totara_get_organisation(
        organisation_id: str | int | None = None,
        organisation_idnumber: str | None = None,
    ) -> dict[str, Any]:
        """Get one organisation via hierarchy_organisation_organisation.

        Provide exactly one of organisation_id or organisation_idnumber.
        Returns found=false and organisation=null when Totara has no match.

        Args:
            organisation_id: Organisation database id.
            organisation_idnumber: Organisation idnumber.
        """
        reference = id_or_idnumber_reference(
            label="organisation",
            record_id=organisation_id,
            idnumber=organisation_idnumber,
        )
        data = client.execute(GET_ORGANISATION_QUERY, {"reference": reference})
        result = data["hierarchy_organisation_organisation"]
        organisation = result.get("organisation")
        return {
            "found": result.get("found"),
            "organisation": (
                _map_hierarchy_item(organisation) if organisation is not None else None
            ),
        }

    @mcp.tool
    def totara_list_positions(
        limit: int = 20,
        cursor: str | None = None,
        name: str | None = None,
        since_timemodified: str | None = None,
    ) -> dict[str, Any]:
        """List positions from Totara via hierarchy_position_positions.

        Args:
            limit: Page size (default 20).
            cursor: Opaque next_cursor from a previous page.
            name: Optional name filter.
            since_timemodified: Optional filter (unix timestamp, numeric string,
                or ISO-8601 date).
        """
        filters: dict[str, Any] = {}
        if name is not None:
            filters["name"] = name
        if since_timemodified is not None:
            filters["since_timemodified"] = since_timemodified
        query = pageable_query(
            limit=limit,
            cursor=cursor,
            filters=filters or None,
        )
        data = client.execute(LIST_POSITIONS_QUERY, {"query": query})
        return page_result(
            data["hierarchy_position_positions"],
            map_item=_map_hierarchy_item,
        )

    @mcp.tool
    def totara_get_position(
        position_id: str | int | None = None,
        position_idnumber: str | None = None,
    ) -> dict[str, Any]:
        """Get one position via hierarchy_position_position.

        Provide exactly one of position_id or position_idnumber.
        Returns found=false and position=null when Totara has no match.

        Args:
            position_id: Position database id.
            position_idnumber: Position idnumber.
        """
        reference = id_or_idnumber_reference(
            label="position",
            record_id=position_id,
            idnumber=position_idnumber,
        )
        data = client.execute(GET_POSITION_QUERY, {"reference": reference})
        result = data["hierarchy_position_position"]
        position = result.get("position")
        return {
            "found": result.get("found"),
            "position": (
                _map_hierarchy_item(position) if position is not None else None
            ),
        }
