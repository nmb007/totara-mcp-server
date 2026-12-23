"""Tests for GraphQL client behaviour and the three MCP tools."""

from __future__ import annotations

import json
from typing import Any

import httpx
import pytest
import respx
from fastmcp import FastMCP

from totara_mcp.config import Settings
from totara_mcp.graphql import GraphQLError, TotaraGraphQLClient
from fastmcp.server.elicitation import (
    AcceptedElicitation,
    CancelledElicitation,
    DeclinedElicitation,
    parse_elicit_response_type,
)

from totara_mcp.operations.courses import LIST_COURSES_QUERY
from totara_mcp.operations.enrolment import ENROL_USER_MUTATION
from totara_mcp.operations.users import (
    CREATE_USER_MUTATION,
    _InputDeclined,
    _missing_user_fields_model,
    _resolve_user_identity,
)
from totara_mcp.refs import exactly_one as _exactly_one
from totara_mcp.tools import register_tools


def _graphql_body(request: httpx.Request) -> dict[str, Any]:
    return json.loads(request.content.decode())


@respx.mock
def test_graphql_execute_posts_query_and_returns_data(
    settings: Settings,
    graphql_client: TotaraGraphQLClient,
) -> None:
    respx.post(settings.token_url).mock(
        return_value=httpx.Response(
            200, json={"access_token": "tok", "expires_in": 3600}
        )
    )
    route = respx.post(settings.graphql_url).mock(
        return_value=httpx.Response(
            200,
            json={"data": {"core_course_courses": {"items": [], "total": 0, "next_cursor": ""}}},
        )
    )

    data = graphql_client.execute(LIST_COURSES_QUERY, {"query": {"pagination": {"limit": 20}}})
    assert data["core_course_courses"]["total"] == 0

    body = _graphql_body(route.calls[0].request)
    assert body["query"] == LIST_COURSES_QUERY
    assert body["variables"]["query"]["pagination"]["limit"] == 20
    assert route.calls[0].request.headers["authorization"] == "Bearer tok"


@respx.mock
def test_graphql_errors_become_tool_error(
    settings: Settings,
    graphql_client: TotaraGraphQLClient,
) -> None:
    respx.post(settings.token_url).mock(
        return_value=httpx.Response(
            200, json={"access_token": "tok", "expires_in": 3600}
        )
    )
    respx.post(settings.graphql_url).mock(
        return_value=httpx.Response(
            200,
            json={"errors": [{"message": "Capability check failed"}]},
        )
    )

    with pytest.raises(GraphQLError, match="Capability check failed"):
        graphql_client.execute(LIST_COURSES_QUERY, {})


@respx.mock
def test_graphql_401_refreshes_token_and_retries(
    settings: Settings,
    graphql_client: TotaraGraphQLClient,
) -> None:
    token_route = respx.post(settings.token_url).mock(
        side_effect=[
            httpx.Response(200, json={"access_token": "old", "expires_in": 3600}),
            httpx.Response(200, json={"access_token": "new", "expires_in": 3600}),
        ]
    )
    gql_route = respx.post(settings.graphql_url).mock(
        side_effect=[
            httpx.Response(401, text="Unauthorized"),
            httpx.Response(200, json={"data": {"ok": True}}),
        ]
    )

    assert graphql_client.execute("query { ok }", {}) == {"ok": True}
    assert token_route.call_count == 2
    assert gql_route.call_count == 2
    assert gql_route.calls[0].request.headers["authorization"] == "Bearer old"
    assert gql_route.calls[1].request.headers["authorization"] == "Bearer new"


def test_exactly_one_requires_single_identifier() -> None:
    assert _exactly_one({"id": "1", "username": None}, label="user") == {"id": "1"}
    with pytest.raises(ValueError, match="exactly one"):
        _exactly_one({"id": "1", "username": "a"}, label="user")
    with pytest.raises(ValueError, match="exactly one"):
        _exactly_one({"id": None, "username": None}, label="user")


@respx.mock
@pytest.mark.asyncio
async def test_totara_list_courses_tool(
    settings: Settings,
    graphql_client: TotaraGraphQLClient,
) -> None:
    respx.post(settings.token_url).mock(
        return_value=httpx.Response(
            200, json={"access_token": "tok", "expires_in": 3600}
        )
    )
    route = respx.post(settings.graphql_url).mock(
        return_value=httpx.Response(
            200,
            json={
                "data": {
                    "core_course_courses": {
                        "items": [
                            {
                                "id": "2",
                                "fullname": "Intro",
                                "shortname": "intro",
                                "idnumber": "C1",
                            }
                        ],
                        "total": 1,
                        "next_cursor": "abc",
                    }
                }
            },
        )
    )

    mcp = FastMCP("test")
    register_tools(mcp, graphql_client)
    tools = await mcp.list_tools()
    names = {tool.name for tool in tools}
    assert {
        "totara_list_courses",
        "totara_create_user",
        "totara_enrol_user",
    }.issubset(names)

    result = await mcp.call_tool(
        "totara_list_courses",
        {"limit": 5, "cursor": "prev", "since_timemodified": "1700000000"},
    )
    # FastMCP may wrap content; unwrap dict from structured content or text
    payload = _tool_payload(result)
    assert payload == {
        "items": [
            {"id": "2", "fullname": "Intro", "shortname": "intro", "idnumber": "C1"}
        ],
        "total": 1,
        "next_cursor": "abc",
    }

    body = _graphql_body(route.calls[0].request)
    assert body["query"] == LIST_COURSES_QUERY
    assert body["variables"]["query"] == {
        "pagination": {"limit": 5, "cursor": "prev"},
        "filters": {"since_timemodified": "1700000000"},
    }


@respx.mock
@pytest.mark.asyncio
async def test_totara_create_user_tool(
    settings: Settings,
    graphql_client: TotaraGraphQLClient,
) -> None:
    respx.post(settings.token_url).mock(
        return_value=httpx.Response(
            200, json={"access_token": "tok", "expires_in": 3600}
        )
    )
    route = respx.post(settings.graphql_url).mock(
        return_value=httpx.Response(
            200,
            json={
                "data": {
                    "core_user_create_user": {
                        "user": {
                            "id": "10",
                            "username": "learner1",
                            "email": "learner1@example.com",
                            "firstname": "Lea",
                            "lastname": "Ner",
                            "idnumber": "E10",
                        }
                    }
                }
            },
        )
    )

    mcp = FastMCP("test")
    register_tools(mcp, graphql_client)
    result = await mcp.call_tool(
        "totara_create_user",
        {
            "username": "learner1",
            "email": "learner1@example.com",
            "firstname": "Lea",
            "lastname": "Ner",
            "idnumber": "E10",
            "auth": "manual",
        },
    )
    payload = _tool_payload(result)
    assert payload["id"] == "10"
    assert payload["username"] == "learner1"

    body = _graphql_body(route.calls[0].request)
    assert body["query"] == CREATE_USER_MUTATION
    assert body["variables"]["input"] == {
        "username": "learner1",
        "email": "learner1@example.com",
        "firstname": "Lea",
        "lastname": "Ner",
        "generate_password": True,
        "idnumber": "E10",
        "auth": "manual",
    }

    tools = await mcp.list_tools()
    create_user = next(tool for tool in tools if tool.name == "totara_create_user")
    assert "Never invent" in (create_user.description or "")
    schema = create_user.parameters
    assert "ctx" not in schema.get("properties", {})
    required = set(schema.get("required") or [])
    assert required.isdisjoint({"username", "email", "firstname", "lastname", "ctx"})
    for name in ("username", "email", "firstname", "lastname"):
        assert "Never invent" in schema["properties"][name]["description"]


class _RecordingElicitor:
    def __init__(self, result: Any) -> None:
        self.result = result
        self.calls: list[tuple[str, type]] = []

    async def elicit(self, message: str, response_type: type) -> Any:
        self.calls.append((message, response_type))
        if isinstance(self.result, Exception):
            raise self.result
        return self.result


@pytest.mark.asyncio
async def test_resolve_user_identity_skips_form_when_complete() -> None:
    ctx = _RecordingElicitor(AssertionError("should not ask"))
    fields = await _resolve_user_identity(
        ctx,
        username=" learner1 ",
        email="learner1@example.com",
        firstname="Lea",
        lastname="Ner",
    )
    assert fields == {
        "username": "learner1",
        "email": "learner1@example.com",
        "firstname": "Lea",
        "lastname": "Ner",
    }
    assert ctx.calls == []


@pytest.mark.asyncio
async def test_resolve_user_identity_asks_only_for_missing_fields() -> None:
    form = _missing_user_fields_model(["email", "lastname"])
    parse_elicit_response_type(form)
    ctx = _RecordingElicitor(
        AcceptedElicitation(data=form(email="learner1@example.com", lastname="Ner"))
    )
    fields = await _resolve_user_identity(
        ctx,
        username="learner1",
        email="  ",
        firstname="Lea",
        lastname=None,
    )
    assert fields == {
        "username": "learner1",
        "email": "learner1@example.com",
        "firstname": "Lea",
        "lastname": "Ner",
    }
    assert len(ctx.calls) == 1
    assert set(ctx.calls[0][1].model_fields) == {"email", "lastname"}


@pytest.mark.asyncio
@pytest.mark.parametrize("action", [DeclinedElicitation(), CancelledElicitation()])
async def test_resolve_user_identity_does_not_create_when_user_stops(
    action: Any,
) -> None:
    ctx = _RecordingElicitor(action)
    result = await _resolve_user_identity(
        ctx,
        username=None,
        email=None,
        firstname=None,
        lastname=None,
    )
    assert isinstance(result, _InputDeclined)
    assert result.missing == ["username", "email", "firstname", "lastname"]
    assert "No user was created" in result.reason


@pytest.mark.asyncio
async def test_resolve_user_identity_errors_when_form_is_unavailable() -> None:
    ctx = _RecordingElicitor(RuntimeError("elicitation is not supported"))
    with pytest.raises(ValueError, match="Missing required user fields: email"):
        await _resolve_user_identity(
            ctx,
            username="learner1",
            email=None,
            firstname="Lea",
            lastname="Ner",
        )


@respx.mock
@pytest.mark.asyncio
async def test_totara_create_user_missing_fields_does_not_call_totara(
    graphql_client: TotaraGraphQLClient,
) -> None:
    mcp = FastMCP("test")
    register_tools(mcp, graphql_client)
    with pytest.raises(Exception, match="Missing required user fields: email"):
        await mcp.call_tool(
            "totara_create_user",
            {"username": "learner1", "firstname": "Lea", "lastname": "Ner"},
        )


@respx.mock
@pytest.mark.asyncio
async def test_totara_create_user_decline_does_not_call_totara(
    graphql_client: TotaraGraphQLClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async def declined(ctx: Any, **kwargs: Any) -> _InputDeclined:
        assert kwargs["email"] is None
        return _InputDeclined(
            missing=["email"],
            reason=(
                "User did not provide required fields: email. No user was created."
            ),
        )

    monkeypatch.setattr(
        "totara_mcp.operations.users._resolve_user_identity",
        declined,
    )
    mcp = FastMCP("test")
    register_tools(mcp, graphql_client)
    result = await mcp.call_tool(
        "totara_create_user",
        {"username": "learner1", "firstname": "Lea", "lastname": "Ner"},
    )
    payload = _tool_payload(result)
    assert payload["created"] is False
    assert payload["missing"] == ["email"]


@respx.mock
@pytest.mark.asyncio
async def test_totara_enrol_user_tool(
    settings: Settings,
    graphql_client: TotaraGraphQLClient,
) -> None:
    respx.post(settings.token_url).mock(
        return_value=httpx.Response(
            200, json={"access_token": "tok", "expires_in": 3600}
        )
    )
    route = respx.post(settings.graphql_url).mock(
        return_value=httpx.Response(
            200,
            json={
                "data": {
                    "enrol_manual_enrol_user": {
                        "success": True,
                        "was_already_enrolled": False,
                        "user": {
                            "id": "10",
                            "username": "learner1",
                            "idnumber": "E10",
                            "email": "learner1@example.com",
                        },
                        "course": {
                            "id": "2",
                            "shortname": "intro",
                            "idnumber": "C1",
                        },
                        "role": {"id": "5", "shortname": "student"},
                    }
                }
            },
        )
    )

    mcp = FastMCP("test")
    register_tools(mcp, graphql_client)
    result = await mcp.call_tool(
        "totara_enrol_user",
        {
            "user_username": "learner1",
            "course_shortname": "intro",
            "role_shortname": "student",
        },
    )
    payload = _tool_payload(result)
    assert payload["success"] is True
    assert payload["was_already_enrolled"] is False
    assert payload["user"]["username"] == "learner1"
    assert payload["course"]["shortname"] == "intro"
    assert payload["role"]["shortname"] == "student"

    body = _graphql_body(route.calls[0].request)
    assert body["query"] == ENROL_USER_MUTATION
    assert body["variables"]["input"] == {
        "user": {"username": "learner1"},
        "course": {"shortname": "intro"},
        "role": {"shortname": "student"},
    }


@respx.mock
@pytest.mark.asyncio
async def test_totara_enrol_user_accepts_integer_ids(
    settings: Settings,
    graphql_client: TotaraGraphQLClient,
) -> None:
    respx.post(settings.token_url).mock(
        return_value=httpx.Response(
            200, json={"access_token": "tok", "expires_in": 3600}
        )
    )
    route = respx.post(settings.graphql_url).mock(
        return_value=httpx.Response(
            200,
            json={
                "data": {
                    "enrol_manual_enrol_user": {
                        "success": True,
                        "was_already_enrolled": False,
                        "user": {
                            "id": "59",
                            "username": "learner1",
                            "idnumber": None,
                            "email": "learner1@example.com",
                        },
                        "course": {
                            "id": "34",
                            "shortname": "intro",
                            "idnumber": None,
                        },
                        "role": {"id": "5", "shortname": "student"},
                    }
                }
            },
        )
    )

    mcp = FastMCP("test")
    register_tools(mcp, graphql_client)
    result = await mcp.call_tool(
        "totara_enrol_user",
        {"user_id": 59, "course_id": 34},
    )
    payload = _tool_payload(result)
    assert payload["success"] is True

    body = _graphql_body(route.calls[0].request)
    assert body["variables"]["input"] == {
        "user": {"id": "59"},
        "course": {"id": "34"},
    }


@pytest.mark.asyncio
async def test_totara_enrol_user_rejects_missing_reference(
    graphql_client: TotaraGraphQLClient,
) -> None:
    mcp = FastMCP("test")
    register_tools(mcp, graphql_client)
    with pytest.raises(Exception, match="exactly one"):
        await mcp.call_tool(
            "totara_enrol_user",
            {"course_shortname": "intro"},
        )


def _tool_payload(result: Any) -> dict[str, Any]:
    """Normalize FastMCP call_tool return shapes into a dict."""
    if isinstance(result, dict):
        return result
    data = getattr(result, "data", None)
    if isinstance(data, dict):
        return data
    structured = getattr(result, "structured_content", None)
    if isinstance(structured, dict):
        return structured
    content = getattr(result, "content", None)
    if content:
        first = content[0]
        text = getattr(first, "text", None)
        if text:
            return json.loads(text)
    raise AssertionError(f"Unexpected tool result shape: {result!r}")
