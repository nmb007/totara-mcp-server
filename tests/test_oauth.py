"""Tests for OAuth client-credentials token caching."""

from __future__ import annotations

import httpx
import pytest
import respx

from totara_mcp.config import Settings
from totara_mcp.oauth import OAuthTokenProvider


@respx.mock
def test_fetches_and_caches_token(settings: Settings, http_client: httpx.Client) -> None:
    route = respx.post(settings.token_url).mock(
        return_value=httpx.Response(
            200,
            json={"access_token": "token-1", "expires_in": 3600, "token_type": "Bearer"},
        )
    )
    provider = OAuthTokenProvider(settings=settings, client=http_client)

    assert provider.get_access_token() == "token-1"
    assert provider.get_access_token() == "token-1"
    assert route.call_count == 1

    request = route.calls[0].request
    assert request.headers["content-type"] == "application/x-www-form-urlencoded"
    body = request.content.decode()
    assert "grant_type=client_credentials" in body
    assert "client_id=client-id" in body
    assert "client_secret=client-secret" in body


@respx.mock
def test_force_refresh_and_invalidate(
    settings: Settings, http_client: httpx.Client
) -> None:
    route = respx.post(settings.token_url).mock(
        side_effect=[
            httpx.Response(200, json={"access_token": "token-1", "expires_in": 3600}),
            httpx.Response(200, json={"access_token": "token-2", "expires_in": 3600}),
            httpx.Response(200, json={"access_token": "token-3", "expires_in": 3600}),
        ]
    )
    provider = OAuthTokenProvider(settings=settings, client=http_client)

    assert provider.get_access_token() == "token-1"
    assert provider.get_access_token(force_refresh=True) == "token-2"
    provider.invalidate()
    assert provider.get_access_token() == "token-3"
    assert route.call_count == 3


@respx.mock
def test_token_http_error_raises(settings: Settings, http_client: httpx.Client) -> None:
    respx.post(settings.token_url).mock(
        return_value=httpx.Response(401, json={"error": "invalid_client"})
    )
    provider = OAuthTokenProvider(settings=settings, client=http_client)

    with pytest.raises(httpx.HTTPStatusError):
        provider.get_access_token()
