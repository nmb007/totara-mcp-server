"""FastMCP server entrypoint for Totara tools (local stdio)."""

from __future__ import annotations

import argparse
import os

import httpx
from fastmcp import FastMCP

from totara_mcp.config import Settings, load_settings
from totara_mcp.graphql import TotaraGraphQLClient
from totara_mcp.oauth import OAuthTokenProvider
from totara_mcp.tools import register_tools

mcp = FastMCP("Totara")

_http_client: httpx.Client | None = None
_settings: Settings | None = None
_graphql: TotaraGraphQLClient | None = None
_tools_registered = False


def configure_server(
    settings: Settings | None = None,
    *,
    http_client: httpx.Client | None = None,
    graphql_client: TotaraGraphQLClient | None = None,
) -> TotaraGraphQLClient:
    """Wire dependencies and register tools once."""
    global _http_client, _settings, _graphql, _tools_registered

    if graphql_client is not None:
        _graphql = graphql_client
    else:
        _settings = settings or load_settings()
        _http_client = http_client or httpx.Client(timeout=60.0)
        tokens = OAuthTokenProvider(settings=_settings, client=_http_client)
        _graphql = TotaraGraphQLClient(
            settings=_settings,
            token_provider=tokens,
            client=_http_client,
        )

    if not _tools_registered:
        register_tools(mcp, _graphql)
        _tools_registered = True

    return _graphql


def main() -> None:
    """Run the MCP server over stdio (local Cursor / uvx / Compose run)."""
    parser = argparse.ArgumentParser(description="Totara MCP server")
    parser.add_argument(
        "--transport",
        choices=("stdio",),
        default=os.environ.get("MCP_TRANSPORT", "stdio"),
        help="MCP transport (default: stdio)",
    )
    args = parser.parse_args()
    if args.transport != "stdio":
        raise SystemExit(f"Unsupported transport: {args.transport!r}")

    settings = load_settings()
    configure_server(settings)
    mcp.run()


if __name__ == "__main__":
    main()
