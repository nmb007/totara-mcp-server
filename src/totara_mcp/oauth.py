"""OAuth 2.0 client-credentials token cache for Totara's external API."""

from __future__ import annotations

import time
from dataclasses import dataclass, field

import httpx

from totara_mcp.config import Settings

# Refresh a little before expiry so a slow GraphQL call does not race the clock.
_EXPIRY_SKEW_SECONDS = 60


@dataclass
class OAuthTokenProvider:
    """Fetch and cache a Totara OAuth access token."""

    settings: Settings
    client: httpx.Client
    _access_token: str | None = field(default=None, init=False, repr=False)
    _expires_at: float = field(default=0.0, init=False, repr=False)

    def invalidate(self) -> None:
        """Drop the cached token so the next call fetches a new one."""
        self._access_token = None
        self._expires_at = 0.0

    def get_access_token(self, *, force_refresh: bool = False) -> str:
        """Return a usable Bearer token, refreshing when needed."""
        now = time.monotonic()
        if (
            not force_refresh
            and self._access_token
            and now < self._expires_at - _EXPIRY_SKEW_SECONDS
        ):
            return self._access_token

        response = self.client.post(
            self.settings.token_url,
            data={
                "grant_type": "client_credentials",
                "client_id": self.settings.totara_client_id,
                "client_secret": self.settings.totara_client_secret,
            },
            headers={"Content-Type": "application/x-www-form-urlencoded"},
        )
        response.raise_for_status()
        payload = response.json()
        token = payload.get("access_token")
        if not token:
            raise RuntimeError("Totara token response did not include access_token")

        expires_in = int(payload.get("expires_in", 3600))
        self._access_token = token
        self._expires_at = time.monotonic() + expires_in
        return token
