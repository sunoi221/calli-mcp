"""MCP tool definitions for the calli `phone` CLI.

Every tool is a thin, stateless translation:

    MCP tool call  ->  `phone --json <command>`  ->  JSON result

There is no event subscription (`phone watch`) and no audio transport here;
those need a long-lived connection and are outside this minimal example.
"""

from __future__ import annotations

import os
from typing import Any

from mcp.server.mcpserver import MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from mcp.types import ToolAnnotations

from .calli import CalliCli, CalliResult

SERVER_NAME = "calli"
SERVER_VERSION = "0.1.0"
DIAL_ENV = "CALLI_MCP_ALLOW_DIAL"


def dial_allowed(explicit: bool | None = None) -> bool:
    """Whether the billable `calli_dial` tool may be called.

    Dialing is disabled by default. The operator opts in with
    `CALLI_MCP_ALLOW_DIAL=1` (or `calli-mcp --allow-dial`).
    """
    if explicit is not None:
        return explicit
    return os.environ.get(DIAL_ENV, "").strip().lower() in {
        "1",
        "true",
        "yes",
        "on",
    }


def _unwrap(result: CalliResult) -> dict[str, Any]:
    """Turn a CLI result into a tool result, or raise a readable tool error."""
    if not result.ok:
        error = result.error
        assert error is not None  # CalliResult is ok xor error
        message = f"error[{error.code}]: {error.message}"
        if error.hint:
            message += f"\nhint: {error.hint}"
        raise ToolError(message)
    data = result.data
    if isinstance(data, dict):
        return data
    if data is None:
        return {}
    return {"result": data}


def create_server(
    cli: CalliCli | None = None,
    *,
    allow_dial: bool | None = None,
) -> MCPServer:
    """Build the MCP server.

    `cli` and `allow_dial` are injectable so tests do not need a real daemon.
    """
    cli = cli or CalliCli()
    can_dial = dial_allowed(allow_dial)

    server = MCPServer(
        SERVER_NAME,
        version=SERVER_VERSION,
        instructions=(
            "Tools for controlling real phone calls through the calli CLI. "
            "Start with calli_status to see whether the daemon and a device are "
            "available. `calli_dial` places a real, potentially billable call; "
            "only call it when the user explicitly asked to dial that number. "
            "Audio and live event streaming are not exposed by this example."
        ),
    )

    @server.tool(
        description=(
            "Show the calli daemon version, backend, and current call. "
            "Use this first to check whether the daemon is reachable."
        ),
        annotations=ToolAnnotations(
            read_only_hint=True,
            destructive_hint=False,
            idempotent_hint=True,
            open_world_hint=False,
        ),
    )
    async def calli_status() -> dict[str, Any]:
        return _unwrap(await cli.status())

    @server.tool(
        description="List phones/devices known to the active calli backend.",
        annotations=ToolAnnotations(
            read_only_hint=True,
            destructive_hint=False,
            idempotent_hint=True,
            open_world_hint=False,
        ),
    )
    async def calli_devices() -> dict[str, Any]:
        return _unwrap(await cli.devices())

    @server.tool(
        description="List calls. calli tracks at most one call at a time.",
        annotations=ToolAnnotations(
            read_only_hint=True,
            destructive_hint=False,
            idempotent_hint=True,
            open_world_hint=False,
        ),
    )
    async def calli_calls() -> dict[str, Any]:
        return _unwrap(await cli.calls())

    @server.tool(
        description=(
            "Place a real phone call to `number`. This is billable and visible "
            "to the callee. Only call this when the user explicitly asked to "
            "dial that number. Disabled unless the operator opted in."
        ),
        annotations=ToolAnnotations(
            read_only_hint=False,
            destructive_hint=True,
            idempotent_hint=False,
            open_world_hint=True,
        ),
    )
    async def calli_dial(number: str) -> dict[str, Any]:
        if not can_dial:
            raise ToolError(
                "dialing is disabled for this MCP server; set "
                f"{DIAL_ENV}=1 in the server environment (or start it with "
                "`calli-mcp --allow-dial`) after deciding that the MCP "
                "client may place real calls"
            )
        return _unwrap(await cli.dial(number))

    @server.tool(
        description="Answer the currently ringing incoming call.",
        annotations=ToolAnnotations(
            read_only_hint=False,
            destructive_hint=False,
            idempotent_hint=False,
            open_world_hint=True,
        ),
    )
    async def calli_answer() -> dict[str, Any]:
        return _unwrap(await cli.answer())

    @server.tool(
        description="Hang up the current call. Fails when there is no call.",
        annotations=ToolAnnotations(
            read_only_hint=False,
            destructive_hint=True,
            idempotent_hint=False,
            open_world_hint=True,
        ),
    )
    async def calli_hangup() -> dict[str, Any]:
        return _unwrap(await cli.hangup())

    return server
