"""Enrolment, unenrol, and course completion tools."""

from __future__ import annotations

from typing import Any

from fastmcp import FastMCP

from totara_mcp.graphql import TotaraGraphQLClient
from totara_mcp.refs import course_reference, short_course, short_user, user_reference

ENROL_USER_MUTATION = """
mutation enrol_manual_enrol_user($input: enrol_manual_enrol_user_input!) {
  enrol_manual_enrol_user(input: $input) {
    success
    was_already_enrolled
    user {
      id
      username
      idnumber
      email
    }
    course {
      id
      shortname
      idnumber
    }
    role {
      id
      shortname
    }
  }
}
""".strip()

IS_USER_ENROLLED_QUERY = """
query core_course_is_user_enrolled(
  $course: core_course_course_reference!
  $user: core_user_user_reference!
) {
  core_course_is_user_enrolled(course: $course, user: $user) {
    user_currently_enrolled
  }
}
""".strip()

UNENROL_USER_MUTATION = """
mutation enrol_manual_unenrol_user($input: enrol_manual_unenrol_user_input!) {
  enrol_manual_unenrol_user(input: $input) {
    success
    user_had_manual_enrolment
    user {
      id
      username
      idnumber
      email
    }
    course {
      id
      shortname
      idnumber
    }
  }
}
""".strip()

GET_COURSE_COMPLETION_QUERY = """
query core_completion_get_course_completion(
  $query: core_completion_get_course_completion_input!
) {
  core_completion_get_course_completion(query: $query) {
    user {
      id
      username
      email
      firstname
      lastname
      idnumber
    }
    course {
      id
      fullname
      shortname
      idnumber
    }
    completion {
      status
      progress
      timecompleted
    }
  }
}
""".strip()


def register(mcp: FastMCP, client: TotaraGraphQLClient) -> None:
    """Register enrolment and completion tools."""

    @mcp.tool
    def totara_enrol_user(
        user_id: str | int | None = None,
        user_username: str | None = None,
        user_idnumber: str | None = None,
        user_email: str | None = None,
        course_id: str | int | None = None,
        course_shortname: str | None = None,
        course_idnumber: str | None = None,
        role_shortname: str | None = None,
    ) -> dict[str, Any]:
        """Manually enrol a user in a course via enrol_manual_enrol_user.

        Provide exactly one user identifier and exactly one course identifier.
        Omit role_shortname to use the enrol instance default (usually Learner).
        user_id and course_id may be sent as a string or an integer.

        Args:
            user_id: User database id.
            user_username: Username.
            user_idnumber: User idnumber.
            user_email: User email.
            course_id: Course database id.
            course_shortname: Course shortname.
            course_idnumber: Course idnumber.
            role_shortname: Optional role shortname (for example "student").
        """
        input_data: dict[str, Any] = {
            "user": user_reference(
                user_id=user_id,
                user_username=user_username,
                user_idnumber=user_idnumber,
                user_email=user_email,
            ),
            "course": course_reference(
                course_id=course_id,
                course_shortname=course_shortname,
                course_idnumber=course_idnumber,
            ),
        }
        if role_shortname is not None:
            input_data["role"] = {"shortname": role_shortname}

        data = client.execute(ENROL_USER_MUTATION, {"input": input_data})
        result = data["enrol_manual_enrol_user"]
        user = result.get("user") or {}
        course = result.get("course") or {}
        role = result.get("role") or {}
        return {
            "success": result.get("success"),
            "was_already_enrolled": result.get("was_already_enrolled"),
            "user": {
                "id": user.get("id"),
                "username": user.get("username"),
                "idnumber": user.get("idnumber"),
                "email": user.get("email"),
            },
            "course": {
                "id": course.get("id"),
                "shortname": course.get("shortname"),
                "idnumber": course.get("idnumber"),
            },
            "role": {
                "id": role.get("id"),
                "shortname": role.get("shortname"),
            },
        }

    @mcp.tool
    def totara_is_user_enrolled(
        user_id: str | int | None = None,
        user_username: str | None = None,
        user_idnumber: str | None = None,
        user_email: str | None = None,
        course_id: str | int | None = None,
        course_shortname: str | None = None,
        course_idnumber: str | None = None,
    ) -> dict[str, Any]:
        """Check whether a user is enrolled in a course via core_course_is_user_enrolled.

        Provide exactly one user identifier and exactly one course identifier.

        Args:
            user_id: User database id.
            user_username: Username.
            user_idnumber: User idnumber.
            user_email: User email.
            course_id: Course database id.
            course_shortname: Course shortname.
            course_idnumber: Course idnumber.
        """
        data = client.execute(
            IS_USER_ENROLLED_QUERY,
            {
                "user": user_reference(
                    user_id=user_id,
                    user_username=user_username,
                    user_idnumber=user_idnumber,
                    user_email=user_email,
                ),
                "course": course_reference(
                    course_id=course_id,
                    course_shortname=course_shortname,
                    course_idnumber=course_idnumber,
                ),
            },
        )
        result = data["core_course_is_user_enrolled"]
        return {"user_currently_enrolled": result.get("user_currently_enrolled")}

    @mcp.tool
    def totara_unenrol_user(
        user_id: str | int | None = None,
        user_username: str | None = None,
        user_idnumber: str | None = None,
        user_email: str | None = None,
        course_id: str | int | None = None,
        course_shortname: str | None = None,
        course_idnumber: str | None = None,
    ) -> dict[str, Any]:
        """Remove manual enrolments for a user from a course via enrol_manual_unenrol_user.

        Call only after the user asked to unenrol. Provide exactly one user
        identifier and exactly one course identifier. Never invent identifiers.
        Does not affect other enrolment types.

        Args:
            user_id: User database id.
            user_username: Username.
            user_idnumber: User idnumber.
            user_email: User email.
            course_id: Course database id.
            course_shortname: Course shortname.
            course_idnumber: Course idnumber.
        """
        input_data = {
            "user": user_reference(
                user_id=user_id,
                user_username=user_username,
                user_idnumber=user_idnumber,
                user_email=user_email,
            ),
            "course": course_reference(
                course_id=course_id,
                course_shortname=course_shortname,
                course_idnumber=course_idnumber,
            ),
        }
        data = client.execute(UNENROL_USER_MUTATION, {"input": input_data})
        result = data["enrol_manual_unenrol_user"]
        user = result.get("user") or {}
        course = result.get("course") or {}
        return {
            "success": result.get("success"),
            "user_had_manual_enrolment": result.get("user_had_manual_enrolment"),
            "user": {
                "id": user.get("id"),
                "username": user.get("username"),
                "idnumber": user.get("idnumber"),
                "email": user.get("email"),
            },
            "course": {
                "id": course.get("id"),
                "shortname": course.get("shortname"),
                "idnumber": course.get("idnumber"),
            },
        }

    @mcp.tool
    def totara_get_course_completion(
        user_id: str | int | None = None,
        user_username: str | None = None,
        user_idnumber: str | None = None,
        user_email: str | None = None,
        course_id: str | int | None = None,
        course_shortname: str | None = None,
        course_idnumber: str | None = None,
    ) -> dict[str, Any]:
        """Get course completion for a user via core_completion_get_course_completion.

        Provide exactly one user identifier and exactly one course identifier.

        Args:
            user_id: User database id.
            user_username: Username.
            user_idnumber: User idnumber.
            user_email: User email.
            course_id: Course database id.
            course_shortname: Course shortname.
            course_idnumber: Course idnumber.
        """
        query = {
            "user": user_reference(
                user_id=user_id,
                user_username=user_username,
                user_idnumber=user_idnumber,
                user_email=user_email,
            ),
            "course": course_reference(
                course_id=course_id,
                course_shortname=course_shortname,
                course_idnumber=course_idnumber,
            ),
        }
        data = client.execute(GET_COURSE_COMPLETION_QUERY, {"query": query})
        result = data["core_completion_get_course_completion"]
        completion = result.get("completion") or {}
        return {
            "user": short_user(result.get("user")),
            "course": short_course(result.get("course")),
            "completion": {
                "status": completion.get("status"),
                "progress": completion.get("progress"),
                "timecompleted": completion.get("timecompleted"),
            },
        }
