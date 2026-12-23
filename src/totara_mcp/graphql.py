"""HTTP client for Totara's external GraphQL endpoint."""

from __future__ import annotations

from typing import Any

import httpx

from totara_mcp.config import Settings
from totara_mcp.oauth import OAuthTokenProvider


class GraphQLError(RuntimeError):
    """Raised when Totara returns GraphQL errors or an unexpected payload."""


class TotaraGraphQLClient:
    """POST one GraphQL operation with Bearer auth and a single 401 retry."""

    def __init__(
        self,
        settings: Settings,
        token_provider: OAuthTokenProvider,
        client: httpx.Client,
    ) -> None:
        self._settings = settings
        self._tokens = token_provider
        self._client = client

    def execute(
        self,
        query: str,
        variables: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """Run a GraphQL document and return the `data` object."""
        payload = {"query": query, "variables": variables or {}}
        response = self._post(payload, force_refresh=False)
        if response.status_code == 401:
            self._tokens.invalidate()
            response = self._post(payload, force_refresh=True)

        if response.status_code >= 400:
            raise GraphQLError(
                f"Totara GraphQL HTTP {response.status_code}: {response.text}"
            )

        body = response.json()
        errors = body.get("errors")
        if errors:
            messages = "; ".join(
                err.get("message", str(err)) if isinstance(err, dict) else str(err)
                for err in errors
            )
            raise GraphQLError(messages)

        data = body.get("data")
        if data is None:
            raise GraphQLError("Totara GraphQL response had no data field")
        return data

    def _post(
        self,
        payload: dict[str, Any],
        *,
        force_refresh: bool,
    ) -> httpx.Response:
        token = self._tokens.get_access_token(force_refresh=force_refresh)
        return self._client.post(
            self._settings.graphql_url,
            json=payload,
            headers={
                "Authorization": f"Bearer {token}",
                "Content-Type": "application/json",
                "Accept": "application/json",
            },
        )
