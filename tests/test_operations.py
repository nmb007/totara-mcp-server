"""Tests for the 21 additional Totara MCP tools."""

from __future__ import annotations

import json
from typing import Any

import httpx
import pytest
import respx
from fastmcp import FastMCP

from totara_mcp.config import Settings
from totara_mcp.graphql import TotaraGraphQLClient
from totara_mcp.operations.audiences import (
    ADD_AUDIENCE_MEMBER_MUTATION,
    IS_AUDIENCE_MEMBER_QUERY,
    LIST_AUDIENCES_QUERY,
)
from totara_mcp.operations.enrolment import (
    GET_COURSE_COMPLETION_QUERY,
    IS_USER_ENROLLED_QUERY,
    UNENROL_USER_MUTATION,
)
from totara_mcp.operations.hierarchy import (
    GET_ORGANISATION_QUERY,
    GET_POSITION_QUERY,
    LIST_ORGANISATIONS_QUERY,
    LIST_POSITIONS_QUERY,
)
from totara_mcp.operations.jobs import (
    GET_JOB_ASSIGNMENT_QUERY,
    LIST_JOB_ASSIGNMENTS_QUERY,
)
from totara_mcp.operations.learning import (
    GET_CERTIFICATION_QUERY,
    GET_PROGRAM_QUERY,
    LIST_CERTIFICATION_GROUPS_QUERY,
    LIST_CERTIFICATIONS_QUERY,
    LIST_PROGRAM_GROUPS_QUERY,
    LIST_PROGRAMS_QUERY,
)
from totara_mcp.operations.seminars import LIST_SEMINARS_QUERY
from totara_mcp.operations.users import GET_USER_QUERY, LIST_USERS_QUERY
from totara_mcp.refs import exactly_one
from totara_mcp.tools import register_tools

EXPECTED_NEW_TOOLS = {
    "totara_list_users",
    "totara_get_user",
    "totara_is_user_enrolled",
    "totara_unenrol_user",
    "totara_get_course_completion",
    "totara_list_audiences",
    "totara_is_audience_member",
    "totara_add_audience_member",
    "totara_list_job_assignments",
    "totara_get_job_assignment",
    "totara_list_organisations",
    "totara_get_organisation",
    "totara_list_positions",
    "totara_get_position",
    "totara_list_programs",
    "totara_get_program",
    "totara_list_program_groups",
    "totara_list_certifications",
    "totara_get_certification",
    "totara_list_certification_groups",
    "totara_list_seminars",
}


def _graphql_body(request: httpx.Request) -> dict[str, Any]:
    return json.loads(request.content.decode())


def _tool_payload(result: Any) -> dict[str, Any]:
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


def _mock_token(settings: Settings) -> None:
    respx.post(settings.token_url).mock(
        return_value=httpx.Response(
            200, json={"access_token": "tok", "expires_in": 3600}
        )
    )


@pytest.mark.asyncio
async def test_all_new_tools_are_registered(
    graphql_client: TotaraGraphQLClient,
) -> None:
    mcp = FastMCP("test")
    register_tools(mcp, graphql_client)
    names = {tool.name for tool in await mcp.list_tools()}
    assert EXPECTED_NEW_TOOLS.issubset(names)
    assert len(EXPECTED_NEW_TOOLS) == 21


@respx.mock
@pytest.mark.asyncio
async def test_totara_list_users(
    settings: Settings,
    graphql_client: TotaraGraphQLClient,
) -> None:
    _mock_token(settings)
    route = respx.post(settings.graphql_url).mock(
        return_value=httpx.Response(
            200,
            json={
                "data": {
                    "core_user_users": {
                        "items": [
                            {
                                "id": "10",
                                "username": "learner1",
                                "email": "a@example.com",
                                "firstname": "Lea",
                                "lastname": "Ner",
                                "idnumber": "E10",
                                "suspended": False,
                            }
                        ],
                        "total": 1,
                        "next_cursor": "n1",
                    }
                }
            },
        )
    )
    mcp = FastMCP("test")
    register_tools(mcp, graphql_client)
    payload = _tool_payload(
        await mcp.call_tool(
            "totara_list_users",
            {
                "limit": 5,
                "cursor": "c0",
                "since_timemodified": "1700000000",
                "status": "all",
            },
        )
    )
    assert payload["total"] == 1
    assert payload["items"][0]["username"] == "learner1"
    body = _graphql_body(route.calls[0].request)
    assert body["query"] == LIST_USERS_QUERY
    assert body["variables"]["query"] == {
        "pagination": {"limit": 5, "cursor": "c0"},
        "filters": {"since_timemodified": "1700000000", "status": "ALL"},
    }


@respx.mock
@pytest.mark.asyncio
async def test_totara_get_user(
    settings: Settings,
    graphql_client: TotaraGraphQLClient,
) -> None:
    _mock_token(settings)
    route = respx.post(settings.graphql_url).mock(
        return_value=httpx.Response(
            200,
            json={
                "data": {
                    "core_user_user_v2": {
                        "found": True,
                        "user": {
                            "id": "10",
                            "username": "learner1",
                            "email": "a@example.com",
                            "firstname": "Lea",
                            "lastname": "Ner",
                            "idnumber": None,
                            "suspended": False,
                        },
                    }
                }
            },
        )
    )
    mcp = FastMCP("test")
    register_tools(mcp, graphql_client)
    payload = _tool_payload(
        await mcp.call_tool("totara_get_user", {"user_username": "learner1"})
    )
    assert payload["found"] is True
    assert payload["user"]["id"] == "10"
    body = _graphql_body(route.calls[0].request)
    assert body["query"] == GET_USER_QUERY
    assert body["variables"]["reference"] == {"username": "learner1"}


@respx.mock
@pytest.mark.asyncio
async def test_totara_is_user_enrolled(
    settings: Settings,
    graphql_client: TotaraGraphQLClient,
) -> None:
    _mock_token(settings)
    route = respx.post(settings.graphql_url).mock(
        return_value=httpx.Response(
            200,
            json={
                "data": {
                    "core_course_is_user_enrolled": {
                        "user_currently_enrolled": True,
                    }
                }
            },
        )
    )
    mcp = FastMCP("test")
    register_tools(mcp, graphql_client)
    payload = _tool_payload(
        await mcp.call_tool(
            "totara_is_user_enrolled",
            {"user_id": 10, "course_shortname": "intro"},
        )
    )
    assert payload == {"user_currently_enrolled": True}
    body = _graphql_body(route.calls[0].request)
    assert body["query"] == IS_USER_ENROLLED_QUERY
    assert body["variables"] == {
        "user": {"id": "10"},
        "course": {"shortname": "intro"},
    }


@respx.mock
@pytest.mark.asyncio
async def test_totara_unenrol_user(
    settings: Settings,
    graphql_client: TotaraGraphQLClient,
) -> None:
    _mock_token(settings)
    route = respx.post(settings.graphql_url).mock(
        return_value=httpx.Response(
            200,
            json={
                "data": {
                    "enrol_manual_unenrol_user": {
                        "success": True,
                        "user_had_manual_enrolment": True,
                        "user": {
                            "id": "10",
                            "username": "learner1",
                            "idnumber": None,
                            "email": "a@example.com",
                        },
                        "course": {
                            "id": "2",
                            "shortname": "intro",
                            "idnumber": "C1",
                        },
                    }
                }
            },
        )
    )
    mcp = FastMCP("test")
    register_tools(mcp, graphql_client)
    payload = _tool_payload(
        await mcp.call_tool(
            "totara_unenrol_user",
            {"user_username": "learner1", "course_idnumber": "C1"},
        )
    )
    assert payload["success"] is True
    assert payload["user_had_manual_enrolment"] is True
    body = _graphql_body(route.calls[0].request)
    assert body["query"] == UNENROL_USER_MUTATION
    assert body["variables"]["input"] == {
        "user": {"username": "learner1"},
        "course": {"idnumber": "C1"},
    }


@respx.mock
@pytest.mark.asyncio
async def test_totara_get_course_completion(
    settings: Settings,
    graphql_client: TotaraGraphQLClient,
) -> None:
    _mock_token(settings)
    route = respx.post(settings.graphql_url).mock(
        return_value=httpx.Response(
            200,
            json={
                "data": {
                    "core_completion_get_course_completion": {
                        "user": {
                            "id": "10",
                            "username": "learner1",
                            "email": "a@example.com",
                            "firstname": "Lea",
                            "lastname": "Ner",
                            "idnumber": None,
                        },
                        "course": {
                            "id": "2",
                            "fullname": "Intro",
                            "shortname": "intro",
                            "idnumber": "C1",
                        },
                        "completion": {
                            "status": "complete",
                            "progress": 100,
                            "timecompleted": "1700000000",
                        },
                    }
                }
            },
        )
    )
    mcp = FastMCP("test")
    register_tools(mcp, graphql_client)
    payload = _tool_payload(
        await mcp.call_tool(
            "totara_get_course_completion",
            {"user_email": "a@example.com", "course_id": "2"},
        )
    )
    assert payload["completion"]["status"] == "complete"
    body = _graphql_body(route.calls[0].request)
    assert body["query"] == GET_COURSE_COMPLETION_QUERY
    assert body["variables"]["query"] == {
        "user": {"email": "a@example.com"},
        "course": {"id": "2"},
    }


@respx.mock
@pytest.mark.asyncio
async def test_totara_list_audiences(
    settings: Settings,
    graphql_client: TotaraGraphQLClient,
) -> None:
    _mock_token(settings)
    route = respx.post(settings.graphql_url).mock(
        return_value=httpx.Response(
            200,
            json={
                "data": {
                    "core_cohort_static_cohorts": {
                        "items": [
                            {
                                "id": "3",
                                "name": "Learners",
                                "idnumber": "AUD1",
                                "active": True,
                                "members_count": 12,
                            }
                        ],
                        "total": 1,
                        "next_cursor": "",
                    }
                }
            },
        )
    )
    mcp = FastMCP("test")
    register_tools(mcp, graphql_client)
    payload = _tool_payload(
        await mcp.call_tool(
            "totara_list_audiences",
            {"limit": 10, "since_timemodified": "1700000000"},
        )
    )
    assert payload["items"][0]["name"] == "Learners"
    body = _graphql_body(route.calls[0].request)
    assert body["query"] == LIST_AUDIENCES_QUERY
    assert body["variables"]["query"] == {
        "pagination": {"limit": 10},
        "filter": {"since_timemodified": "1700000000"},
    }


@respx.mock
@pytest.mark.asyncio
async def test_totara_is_audience_member(
    settings: Settings,
    graphql_client: TotaraGraphQLClient,
) -> None:
    _mock_token(settings)
    route = respx.post(settings.graphql_url).mock(
        return_value=httpx.Response(
            200,
            json={"data": {"core_cohort_is_user_member": {"user_is_member": False}}},
        )
    )
    mcp = FastMCP("test")
    register_tools(mcp, graphql_client)
    payload = _tool_payload(
        await mcp.call_tool(
            "totara_is_audience_member",
            {"user_id": "10", "audience_idnumber": "AUD1"},
        )
    )
    assert payload == {"user_is_member": False}
    body = _graphql_body(route.calls[0].request)
    assert body["query"] == IS_AUDIENCE_MEMBER_QUERY
    assert body["variables"] == {
        "user": {"id": "10"},
        "cohort": {"idnumber": "AUD1"},
    }


@respx.mock
@pytest.mark.asyncio
async def test_totara_add_audience_member(
    settings: Settings,
    graphql_client: TotaraGraphQLClient,
) -> None:
    _mock_token(settings)
    route = respx.post(settings.graphql_url).mock(
        return_value=httpx.Response(
            200,
            json={
                "data": {
                    "core_cohort_add_cohort_member": {
                        "success": True,
                        "was_already_member": False,
                        "user": {
                            "id": "10",
                            "username": "learner1",
                            "idnumber": None,
                            "email": "a@example.com",
                        },
                        "cohort": {
                            "id": "3",
                            "name": "Learners",
                            "idnumber": "AUD1",
                        },
                    }
                }
            },
        )
    )
    mcp = FastMCP("test")
    register_tools(mcp, graphql_client)
    payload = _tool_payload(
        await mcp.call_tool(
            "totara_add_audience_member",
            {"user_username": "learner1", "audience_id": 3},
        )
    )
    assert payload["success"] is True
    assert payload["audience"]["id"] == "3"
    body = _graphql_body(route.calls[0].request)
    assert body["query"] == ADD_AUDIENCE_MEMBER_MUTATION
    assert body["variables"] == {
        "user": {"username": "learner1"},
        "cohort": {"id": "3"},
    }


@respx.mock
@pytest.mark.asyncio
async def test_totara_list_job_assignments(
    settings: Settings,
    graphql_client: TotaraGraphQLClient,
) -> None:
    _mock_token(settings)
    route = respx.post(settings.graphql_url).mock(
        return_value=httpx.Response(
            200,
            json={
                "data": {
                    "totara_job_job_assignments": {
                        "items": [
                            {
                                "id": "7",
                                "idnumber": "JA1",
                                "fullname": "Engineer",
                                "shortname": "eng",
                                "startdate": None,
                                "enddate": None,
                                "user": {
                                    "id": "10",
                                    "username": "learner1",
                                    "idnumber": None,
                                },
                                "position": {
                                    "id": "1",
                                    "idnumber": "P1",
                                    "fullname": "Dev",
                                },
                                "organisation": None,
                            }
                        ],
                        "total": 1,
                        "next_cursor": "",
                    }
                }
            },
        )
    )
    mcp = FastMCP("test")
    register_tools(mcp, graphql_client)
    payload = _tool_payload(await mcp.call_tool("totara_list_job_assignments", {}))
    assert payload["items"][0]["idnumber"] == "JA1"
    assert payload["items"][0]["position"]["fullname"] == "Dev"
    body = _graphql_body(route.calls[0].request)
    assert body["query"] == LIST_JOB_ASSIGNMENTS_QUERY
    assert body["variables"]["query"] == {"pagination": {"limit": 20}}


@respx.mock
@pytest.mark.asyncio
async def test_totara_get_job_assignment_by_user(
    settings: Settings,
    graphql_client: TotaraGraphQLClient,
) -> None:
    _mock_token(settings)
    route = respx.post(settings.graphql_url).mock(
        return_value=httpx.Response(
            200,
            json={
                "data": {
                    "totara_job_job_assignment": {
                        "found": True,
                        "job_assignment": {
                            "id": "7",
                            "idnumber": "JA1",
                            "fullname": "Engineer",
                            "shortname": "eng",
                            "startdate": None,
                            "enddate": None,
                            "user": {
                                "id": "10",
                                "username": "learner1",
                                "idnumber": None,
                            },
                            "position": None,
                            "organisation": None,
                        },
                    }
                }
            },
        )
    )
    mcp = FastMCP("test")
    register_tools(mcp, graphql_client)
    payload = _tool_payload(
        await mcp.call_tool(
            "totara_get_job_assignment",
            {"user_username": "learner1"},
        )
    )
    assert payload["found"] is True
    body = _graphql_body(route.calls[0].request)
    assert body["query"] == GET_JOB_ASSIGNMENT_QUERY
    assert body["variables"]["target_job"] == {
        "user": {"username": "learner1"},
    }


@respx.mock
@pytest.mark.asyncio
async def test_totara_list_and_get_organisation(
    settings: Settings,
    graphql_client: TotaraGraphQLClient,
) -> None:
    _mock_token(settings)
    route = respx.post(settings.graphql_url).mock(
        side_effect=[
            httpx.Response(
                200,
                json={
                    "data": {
                        "hierarchy_organisation_organisations": {
                            "items": [
                                {
                                    "id": "4",
                                    "fullname": "HQ",
                                    "shortname": "hq",
                                    "idnumber": "ORG1",
                                    "visible": True,
                                }
                            ],
                            "total": 1,
                            "next_cursor": "",
                        }
                    }
                },
            ),
            httpx.Response(
                200,
                json={
                    "data": {
                        "hierarchy_organisation_organisation": {
                            "found": True,
                            "organisation": {
                                "id": "4",
                                "fullname": "HQ",
                                "shortname": "hq",
                                "idnumber": "ORG1",
                                "visible": True,
                            },
                        }
                    }
                },
            ),
        ]
    )
    mcp = FastMCP("test")
    register_tools(mcp, graphql_client)
    listed = _tool_payload(
        await mcp.call_tool(
            "totara_list_organisations",
            {"name": "HQ", "since_timemodified": "1700000000"},
        )
    )
    assert listed["items"][0]["idnumber"] == "ORG1"
    got = _tool_payload(
        await mcp.call_tool(
            "totara_get_organisation",
            {"organisation_idnumber": "ORG1"},
        )
    )
    assert got["found"] is True
    assert _graphql_body(route.calls[0].request)["query"] == LIST_ORGANISATIONS_QUERY
    assert _graphql_body(route.calls[0].request)["variables"]["query"] == {
        "pagination": {"limit": 20},
        "filters": {"name": "HQ", "since_timemodified": "1700000000"},
    }
    assert _graphql_body(route.calls[1].request)["query"] == GET_ORGANISATION_QUERY
    assert _graphql_body(route.calls[1].request)["variables"]["reference"] == {
        "idnumber": "ORG1",
    }


@respx.mock
@pytest.mark.asyncio
async def test_totara_list_and_get_position(
    settings: Settings,
    graphql_client: TotaraGraphQLClient,
) -> None:
    _mock_token(settings)
    route = respx.post(settings.graphql_url).mock(
        side_effect=[
            httpx.Response(
                200,
                json={
                    "data": {
                        "hierarchy_position_positions": {
                            "items": [
                                {
                                    "id": "5",
                                    "fullname": "Manager",
                                    "shortname": "mgr",
                                    "idnumber": "POS1",
                                    "visible": True,
                                }
                            ],
                            "total": 1,
                            "next_cursor": "",
                        }
                    }
                },
            ),
            httpx.Response(
                200,
                json={
                    "data": {
                        "hierarchy_position_position": {
                            "found": False,
                            "position": None,
                        }
                    }
                },
            ),
        ]
    )
    mcp = FastMCP("test")
    register_tools(mcp, graphql_client)
    listed = _tool_payload(await mcp.call_tool("totara_list_positions", {"limit": 3}))
    assert listed["items"][0]["fullname"] == "Manager"
    got = _tool_payload(
        await mcp.call_tool("totara_get_position", {"position_id": 99})
    )
    assert got == {"found": False, "position": None}
    assert _graphql_body(route.calls[0].request)["query"] == LIST_POSITIONS_QUERY
    assert _graphql_body(route.calls[1].request)["query"] == GET_POSITION_QUERY
    assert _graphql_body(route.calls[1].request)["variables"]["reference"] == {
        "id": "99",
    }


@respx.mock
@pytest.mark.asyncio
async def test_totara_programs_and_groups(
    settings: Settings,
    graphql_client: TotaraGraphQLClient,
) -> None:
    _mock_token(settings)
    route = respx.post(settings.graphql_url).mock(
        side_effect=[
            httpx.Response(
                200,
                json={
                    "data": {
                        "totara_program_programs_v2": {
                            "items": [
                                {
                                    "id": "8",
                                    "fullname": "Onboarding",
                                    "shortname": "onb",
                                    "idnumber": "PRG1",
                                    "visible": True,
                                }
                            ],
                            "total": 1,
                            "next_cursor": "",
                        }
                    }
                },
            ),
            httpx.Response(
                200,
                json={
                    "data": {
                        "totara_program_program_v2": {
                            "found": True,
                            "program": {
                                "id": "8",
                                "fullname": "Onboarding",
                                "shortname": "onb",
                                "idnumber": "PRG1",
                                "visible": True,
                            },
                        }
                    }
                },
            ),
            httpx.Response(
                200,
                json={
                    "data": {
                        "totara_program_groups": {
                            "items": [
                                {
                                    "id": "11",
                                    "name": "Default",
                                    "can_self_enrol": True,
                                    "can_self_unenrol": False,
                                }
                            ],
                            "total": 1,
                            "next_cursor": "",
                        }
                    }
                },
            ),
        ]
    )
    mcp = FastMCP("test")
    register_tools(mcp, graphql_client)
    listed = _tool_payload(await mcp.call_tool("totara_list_programs", {}))
    assert listed["items"][0]["idnumber"] == "PRG1"
    got = _tool_payload(
        await mcp.call_tool("totara_get_program", {"program_idnumber": "PRG1"})
    )
    assert got["found"] is True
    groups = _tool_payload(
        await mcp.call_tool(
            "totara_list_program_groups",
            {"program_id": 8},
        )
    )
    assert groups["items"][0]["id"] == "11"
    assert _graphql_body(route.calls[0].request)["query"] == LIST_PROGRAMS_QUERY
    assert _graphql_body(route.calls[1].request)["query"] == GET_PROGRAM_QUERY
    assert _graphql_body(route.calls[2].request)["query"] == LIST_PROGRAM_GROUPS_QUERY
    assert _graphql_body(route.calls[2].request)["variables"]["query"] == {
        "pagination": {"limit": 20},
        "filters": {"program": {"id": "8"}},
    }


@respx.mock
@pytest.mark.asyncio
async def test_totara_certifications_and_groups(
    settings: Settings,
    graphql_client: TotaraGraphQLClient,
) -> None:
    _mock_token(settings)
    route = respx.post(settings.graphql_url).mock(
        side_effect=[
            httpx.Response(
                200,
                json={
                    "data": {
                        "totara_certification_certifications_v2": {
                            "items": [
                                {
                                    "id": "9",
                                    "fullname": "Safety",
                                    "shortname": "safe",
                                    "idnumber": "CERT1",
                                    "visible": True,
                                }
                            ],
                            "total": 1,
                            "next_cursor": "",
                        }
                    }
                },
            ),
            httpx.Response(
                200,
                json={
                    "data": {
                        "totara_certification_certification_v2": {
                            "found": True,
                            "certification": {
                                "id": "9",
                                "fullname": "Safety",
                                "shortname": "safe",
                                "idnumber": "CERT1",
                                "visible": True,
                            },
                        }
                    }
                },
            ),
            httpx.Response(
                200,
                json={
                    "data": {
                        "totara_certification_groups": {
                            "items": [
                                {
                                    "id": "12",
                                    "name": "Cohort A",
                                    "can_self_enrol": False,
                                    "can_self_unenrol": False,
                                }
                            ],
                            "total": 1,
                            "next_cursor": "",
                        }
                    }
                },
            ),
        ]
    )
    mcp = FastMCP("test")
    register_tools(mcp, graphql_client)
    listed = _tool_payload(await mcp.call_tool("totara_list_certifications", {}))
    assert listed["items"][0]["idnumber"] == "CERT1"
    got = _tool_payload(
        await mcp.call_tool(
            "totara_get_certification",
            {"certification_id": "9"},
        )
    )
    assert got["found"] is True
    groups = _tool_payload(
        await mcp.call_tool(
            "totara_list_certification_groups",
            {"certification_idnumber": "CERT1"},
        )
    )
    assert groups["items"][0]["name"] == "Cohort A"
    assert _graphql_body(route.calls[0].request)["query"] == LIST_CERTIFICATIONS_QUERY
    assert _graphql_body(route.calls[1].request)["query"] == GET_CERTIFICATION_QUERY
    assert (
        _graphql_body(route.calls[2].request)["query"] == LIST_CERTIFICATION_GROUPS_QUERY
    )
    assert _graphql_body(route.calls[2].request)["variables"]["query"] == {
        "pagination": {"limit": 20},
        "filters": {"certification": {"idnumber": "CERT1"}},
    }


@respx.mock
@pytest.mark.asyncio
async def test_totara_list_seminars(
    settings: Settings,
    graphql_client: TotaraGraphQLClient,
) -> None:
    _mock_token(settings)
    route = respx.post(settings.graphql_url).mock(
        return_value=httpx.Response(
            200,
            json={
                "data": {
                    "mod_facetoface_seminars_in_course": {
                        "items": [
                            {
                                "id": "15",
                                "name": "Workshop",
                                "shortname": "ws",
                            }
                        ],
                        "total": 1,
                    }
                }
            },
        )
    )
    mcp = FastMCP("test")
    register_tools(mcp, graphql_client)
    payload = _tool_payload(
        await mcp.call_tool(
            "totara_list_seminars",
            {
                "course_shortname": "intro",
                "since_timemodified": "1700000000",
            },
        )
    )
    assert payload == {
        "items": [{"id": "15", "name": "Workshop", "shortname": "ws"}],
        "total": 1,
    }
    body = _graphql_body(route.calls[0].request)
    assert body["query"] == LIST_SEMINARS_QUERY
    assert body["variables"] == {
        "course": {"shortname": "intro"},
        "query": {"filters": {"since_timemodified": "1700000000"}},
    }


@pytest.mark.parametrize(
    ("tool_name", "args"),
    [
        ("totara_get_user", {}),
        ("totara_is_user_enrolled", {"course_shortname": "intro"}),
        ("totara_unenrol_user", {"user_username": "a"}),
        ("totara_get_course_completion", {"user_id": 1, "course_id": 2, "course_shortname": "x"}),
        ("totara_is_audience_member", {"user_username": "a"}),
        ("totara_add_audience_member", {"user_username": "a", "audience_id": 1, "audience_idnumber": "x"}),
        ("totara_get_job_assignment", {}),
        ("totara_get_organisation", {}),
        ("totara_get_position", {"position_id": 1, "position_idnumber": "x"}),
        ("totara_get_program", {}),
        ("totara_list_program_groups", {"program_id": 1, "program_idnumber": "x"}),
        ("totara_get_certification", {}),
        ("totara_list_certification_groups", {"certification_id": 1, "certification_idnumber": "x"}),
        ("totara_list_seminars", {}),
    ],
)
@pytest.mark.asyncio
async def test_exactly_one_failures(
    graphql_client: TotaraGraphQLClient,
    tool_name: str,
    args: dict[str, Any],
) -> None:
    mcp = FastMCP("test")
    register_tools(mcp, graphql_client)
    with pytest.raises(Exception, match="exactly one"):
        await mcp.call_tool(tool_name, args)


def test_exactly_one_helper() -> None:
    assert exactly_one({"id": "1", "idnumber": None}, label="audience") == {"id": "1"}
    with pytest.raises(ValueError, match="exactly one"):
        exactly_one({"id": "1", "idnumber": "x"}, label="audience")
