"""User list, lookup, and create tools."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Protocol

from fastmcp import Context, FastMCP
from fastmcp.server.elicitation import AcceptedElicitation
from pydantic import BaseModel, Field, create_model

from totara_mcp.graphql import TotaraGraphQLClient
from totara_mcp.refs import page_result, pageable_query, short_user, user_reference

LIST_USERS_QUERY = """
query core_user_users($query: core_user_users_query) {
  core_user_users(query: $query) {
    items {
      id
      username
      email
      firstname
      lastname
      idnumber
      suspended
    }
    total
    next_cursor
  }
}
""".strip()

GET_USER_QUERY = """
query core_user_user_v2($reference: core_user_user_reference!) {
  core_user_user_v2(reference: $reference) {
    found
    user {
      id
      username
      email
      firstname
      lastname
      idnumber
      suspended
    }
  }
}
""".strip()

CREATE_USER_MUTATION = """
mutation core_user_create_user($input: core_user_create_user_input!) {
  core_user_create_user(input: $input) {
    user {
      id
      idnumber
      username
      email
      firstname
      lastname
    }
  }
}
""".strip()

_USER_STATUSES = frozenset({"ACTIVE", "SUSPENDED", "ALL"})

_REQUIRED_USER_FIELDS: tuple[tuple[str, str, str], ...] = (
    ("username", "Username", "Unique username for the new Totara user."),
    ("email", "Email", "Unique email address for the new Totara user."),
    ("firstname", "First name", "First name of the new Totara user."),
    ("lastname", "Last name", "Last name of the new Totara user."),
)


class _Elicitor(Protocol):
    async def elicit(
        self,
        message: str,
        response_type: type[BaseModel],
    ) -> Any: ...


@dataclass(frozen=True)
class _InputDeclined:
    missing: list[str]
    reason: str


def _blank(value: str | None) -> bool:
    return value is None or not value.strip()


def _missing_user_fields_model(missing: list[str]) -> type[BaseModel]:
    """Build a flat elicitation form for the fields the user still owes us."""
    labels = {
        name: (title, description)
        for name, title, description in _REQUIRED_USER_FIELDS
    }
    fields: dict[str, Any] = {
        name: (
            str,
            Field(title=labels[name][0], description=labels[name][1]),
        )
        for name in missing
    }
    return create_model("TotaraUserFields", **fields)


async def _resolve_user_identity(
    ctx: _Elicitor,
    *,
    username: str | None,
    email: str | None,
    firstname: str | None,
    lastname: str | None,
) -> dict[str, str] | _InputDeclined:
    """Use caller-supplied identity fields, or ask the user for the rest.

    A decline or cancel returns ``_InputDeclined`` and does not create a user.
    If the client cannot show a form, raise ``ValueError`` listing the missing
    fields so the caller asks the user instead of inventing values.
    """
    provided = {
        "username": username,
        "email": email,
        "firstname": firstname,
        "lastname": lastname,
    }
    missing = [
        name
        for name, _title, _description in _REQUIRED_USER_FIELDS
        if _blank(provided[name])
    ]
    if not missing:
        return {name: provided[name].strip() for name in provided}

    form = _missing_user_fields_model(missing)
    try:
        result = await ctx.elicit(
            "These details are required to create a Totara user. Enter each missing value.",
            response_type=form,
        )
    except Exception as exc:
        names = ", ".join(missing)
        raise ValueError(
            f"Missing required user fields: {names}. "
            "Ask the user for these values before creating a user. "
            "Do not invent them."
        ) from exc

    if not isinstance(result, AcceptedElicitation):
        names = ", ".join(missing)
        return _InputDeclined(
            missing=missing,
            reason=(
                f"User did not provide required fields: {names}. No user was created."
            ),
        )

    for name in missing:
        filled = getattr(result.data, name, None)
        if _blank(filled):
            raise ValueError(
                f"Missing required user fields: {name}. "
                "Ask the user for this value. Do not invent it."
            )
        provided[name] = filled.strip()

    return {name: provided[name].strip() for name in provided}


def register(mcp: FastMCP, client: TotaraGraphQLClient) -> None:
    """Register user tools."""

    @mcp.tool
    def totara_list_users(
        limit: int = 20,
        cursor: str | None = None,
        since_timemodified: str | None = None,
        since_timecreated: str | None = None,
        status: str | None = None,
    ) -> dict[str, Any]:
        """List users from Totara via core_user_users.

        By default Totara returns only active (non-suspended) users. Deleted
        users are never returned.

        Args:
            limit: Page size (default 20).
            cursor: Opaque next_cursor from a previous page.
            since_timemodified: Optional filter (unix timestamp, numeric string,
                or ISO-8601 date).
            since_timecreated: Optional filter (unix timestamp, numeric string,
                or ISO-8601 date).
            status: Optional ACTIVE, SUSPENDED, or ALL. Omit for Totara's
                active-only default.
        """
        filters: dict[str, Any] = {}
        if since_timemodified is not None:
            filters["since_timemodified"] = since_timemodified
        if since_timecreated is not None:
            filters["since_timecreated"] = since_timecreated
        if status is not None:
            normalized = status.strip().upper()
            if normalized not in _USER_STATUSES:
                raise ValueError(
                    "status must be one of: ACTIVE, SUSPENDED, ALL. "
                    f"Got {status!r}."
                )
            filters["status"] = normalized

        query = pageable_query(
            limit=limit,
            cursor=cursor,
            filters=filters or None,
        )
        data = client.execute(LIST_USERS_QUERY, {"query": query})
        return page_result(
            data["core_user_users"],
            map_item=lambda item: short_user(item),
        )

    @mcp.tool
    def totara_get_user(
        user_id: str | int | None = None,
        user_username: str | None = None,
        user_idnumber: str | None = None,
        user_email: str | None = None,
    ) -> dict[str, Any]:
        """Get one Totara user via core_user_user_v2.

        Provide exactly one user identifier. Returns found=false and user=null
        when Totara has no matching user.

        Args:
            user_id: User database id.
            user_username: Username.
            user_idnumber: User idnumber.
            user_email: User email.
        """
        reference = user_reference(
            user_id=user_id,
            user_username=user_username,
            user_idnumber=user_idnumber,
            user_email=user_email,
        )
        data = client.execute(GET_USER_QUERY, {"reference": reference})
        result = data["core_user_user_v2"]
        return {
            "found": result.get("found"),
            "user": short_user(result.get("user")),
        }

    @mcp.tool
    async def totara_create_user(
        ctx: Context,
        username: str | None = None,
        email: str | None = None,
        firstname: str | None = None,
        lastname: str | None = None,
        idnumber: str | None = None,
        auth: str | None = None,
    ) -> dict[str, Any]:
        """Create a Totara user via core_user_create_user.

        Pass username, email, firstname, and lastname only when the user
        explicitly supplied them. Never invent, guess, or use a placeholder
        for those fields. Omit any of them the user did not provide. This
        tool asks the user for the missing values before creating an account.

        Always asks Totara to generate a password and email it
        (generate_password=true). Callers never supply a password.

        Args:
            username: Unique username. Pass only a value the user explicitly
                provided. Never invent one.
            email: Unique email address. Pass only a value the user explicitly
                provided. Never invent one.
            firstname: First name. Pass only a value the user explicitly
                provided. Never invent one.
            lastname: Last name. Pass only a value the user explicitly
                provided. Never invent one.
            idnumber: Optional external id number. Omit unless the user
                supplied it.
            auth: Auth plugin shortname (for example "manual"). Omit unless
                the user supplied it.
        """
        identity = await _resolve_user_identity(
            ctx,
            username=username,
            email=email,
            firstname=firstname,
            lastname=lastname,
        )
        if isinstance(identity, _InputDeclined):
            return {
                "created": False,
                "missing": identity.missing,
                "reason": identity.reason,
            }

        input_data: dict[str, Any] = {
            "username": identity["username"],
            "email": identity["email"],
            "firstname": identity["firstname"],
            "lastname": identity["lastname"],
            "generate_password": True,
        }
        if idnumber is not None:
            input_data["idnumber"] = idnumber
        if auth is not None:
            input_data["auth"] = auth

        data = client.execute(CREATE_USER_MUTATION, {"input": input_data})
        user = data["core_user_create_user"]["user"]
        return {
            "id": user.get("id"),
            "username": user.get("username"),
            "email": user.get("email"),
            "firstname": user.get("firstname"),
            "lastname": user.get("lastname"),
            "idnumber": user.get("idnumber"),
        }
