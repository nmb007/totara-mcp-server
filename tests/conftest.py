"""Shared pytest fixtures."""

from __future__ import annotations

import httpx
import pytest

from totara_mcp.config import Settings
from totara_mcp.graphql import TotaraGraphQLClient
from totara_mcp.oauth import OAuthTokenProvider


@pytest.fixture
def settings() -> Settings:
    return Settings(
        totara_base_url="https://totara.test",
        totara_client_id="client-id",
        totara_client_secret="client-secret",
    )


@pytest.fixture
def http_client() -> httpx.Client:
    with httpx.Client() as client:
        yield client


@pytest.fixture
def token_provider(settings: Settings, http_client: httpx.Client) -> OAuthTokenProvider:
    return OAuthTokenProvider(settings=settings, client=http_client)


@pytest.fixture
def graphql_client(
    settings: Settings,
    token_provider: OAuthTokenProvider,
    http_client: httpx.Client,
) -> TotaraGraphQLClient:
    return TotaraGraphQLClient(
        settings=settings,
        token_provider=token_provider,
        client=http_client,
    )
