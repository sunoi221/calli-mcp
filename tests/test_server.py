from __future__ import annotations

import pytest
from mcp.server.mcpserver.exceptions import ToolError

from calli_mcp.calli import CalliCli
from calli_mcp.server import DIAL_ENV, create_server, dial_allowed

EXPECTED_TOOLS = {
    "calli_status",
    "calli_devices",
    "calli_calls",
    "calli_dial",
    "calli_answer",
    "calli_hangup",
}


async def test_server_exposes_expected_tools(calli_ok: str) -> None:
    server = create_server(CalliCli(calli=calli_ok), allow_dial=False)

    tools = {tool.name: tool for tool in await server.list_tools()}

    assert set(tools) == EXPECTED_TOOLS
    assert tools["calli_status"].annotations.read_only_hint is True
    assert tools["calli_dial"].annotations.destructive_hint is True
    assert "billable" in (tools["calli_dial"].description or "")


async def test_status_tool_returns_structured_data(calli_ok: str) -> None:
    server = create_server(CalliCli(calli=calli_ok), allow_dial=False)

    result = await server.call_tool("calli_status", {})

    assert result.is_error is False
    assert result.structured_content == {
        "daemon_version": "0.1.0",
        "protocol_version": 1,
        "backend": "mock",
        "call": None,
    }


async def test_devices_tool(calli_ok: str) -> None:
    server = create_server(CalliCli(calli=calli_ok), allow_dial=False)

    result = await server.call_tool("calli_devices", {})

    assert result.structured_content["devices"][0]["id"] == "mock-0"


async def test_dial_is_disabled_by_default(calli_ok: str) -> None:
    server = create_server(CalliCli(calli=calli_ok), allow_dial=False)

    with pytest.raises(ToolError, match="dialing is disabled"):
        await server.call_tool("calli_dial", {"number": "+819012345678"})


async def test_dial_when_allowed(calli_ok: str) -> None:
    server = create_server(CalliCli(calli=calli_ok), allow_dial=True)

    result = await server.call_tool("calli_dial", {"number": "+819012345678"})

    assert result.structured_content["call"]["number"] == "+819012345678"


async def test_cli_error_becomes_tool_error(calli_error: str) -> None:
    server = create_server(CalliCli(calli=calli_error), allow_dial=False)

    with pytest.raises(ToolError, match=r"error\[busy\]"):
        await server.call_tool("calli_status", {})


def test_dial_flag_from_environment(monkeypatch) -> None:
    monkeypatch.delenv(DIAL_ENV, raising=False)
    assert dial_allowed() is False

    monkeypatch.setenv(DIAL_ENV, "1")
    assert dial_allowed() is True

    monkeypatch.setenv(DIAL_ENV, "0")
    assert dial_allowed() is False

    # An explicit operator/CLI decision wins over the environment.
    assert dial_allowed(True) is True
    assert dial_allowed(False) is False


def test_check_command_succeeds(calli_ok: str, capsys) -> None:
    from calli_mcp.cli import main

    assert main(["--calli", calli_ok, "--check"]) == 0

    output = capsys.readouterr().out
    assert '"backend": "mock"' in output
    assert "dial:   disabled" in output


def test_check_accepts_deprecated_phone_flag(calli_ok: str, capsys) -> None:
    from calli_mcp.cli import main

    assert main(["--phone", calli_ok, "--check"]) == 0

    output = capsys.readouterr().out
    assert '"backend": "mock"' in output


def test_check_command_reports_cli_error(calli_error: str, capsys) -> None:
    from calli_mcp.cli import main

    assert main(["--calli", calli_error, "--check"]) == 1

    captured = capsys.readouterr()
    assert "error[busy]" in captured.err
