"""Environment configuration for the Totara MCP server."""

from __future__ import annotations

import os
from dataclasses import dataclass


@dataclass(frozen=True)
class Settings:
    """Runtime settings loaded from the environment."""

    totara_base_url: str
    totara_client_id: str
    totara_client_secret: str

    @property
    def token_url(self) -> str:
        return f"{self.totara_base_url}/totara/oauth2/token.php"

    @property
    def graphql_url(self) -> str:
        return f"{self.totara_base_url}/api/graphql.php"


def _require(name: str) -> str:
    value = os.environ.get(name, "").strip()
    if not value:
        raise ValueError(
            f"Missing required environment variable {name}. "
            "Copy .env.example to .env and set Totara credentials."
        )
    return value


def load_settings() -> Settings:
    """Load settings from the process environment."""
    base_url = _require("TOTARA_BASE_URL").rstrip("/")

    return Settings(
        totara_base_url=base_url,
        totara_client_id=_require("TOTARA_CLIENT_ID"),
        totara_client_secret=_require("TOTARA_CLIENT_SECRET"),
    )
