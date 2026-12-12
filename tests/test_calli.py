from __future__ import annotations

import pytest

from calli_mcp.calli import CalliCli, default_calli


async def test_status_reads_json(calli_ok: str) -> None:
    result = await CalliCli(calli=calli_ok).status()

    assert result.ok
    assert result.data["backend"] == "mock"
    assert result.data["call"] is None
    assert result.error is None


async def test_devices_and_calls(calli_ok: str) -> None:
    cli = CalliCli(calli=calli_ok)

    devices = await cli.devices()
    assert devices.ok
    assert devices.data["devices"][0]["backend"] == "mock"

    calls = await cli.calls()
    assert calls.ok
    assert calls.data["calls"] == []


async def test_dial_passes_number_and_yes(calli_ok: str) -> None:
    result = await CalliCli(calli=calli_ok).dial("+819012345678")

    assert result.ok
    assert result.data["call"]["number"] == "+819012345678"
    assert result.data["call"]["state"] == "dialing"


async def test_socket_is_passed_through(calli_ok: str) -> None:
    # The fake script ignores --socket, but the CLI must still receive it.
    result = await CalliCli(calli=calli_ok, socket="/tmp/calli-test.sock").status()
    assert result.ok


async def test_cli_error_json_is_structured(calli_error: str) -> None:
    result = await CalliCli(calli=calli_error).status()

    assert not result.ok
    assert result.exit_code == 1
    assert result.error is not None
    assert result.error.code == "busy"
    assert result.error.hint == "hang up the current call first: `calli hangup`"


async def test_daemon_unreachable_exit_code(make_calli) -> None:
    calli = make_calli(
        """
import sys
print("cannot reach phoned on /tmp/calli/phoned.sock", file=sys.stderr)
sys.exit(3)
"""
    )
    result = await CalliCli(calli=calli).status()

    assert not result.ok
    assert result.exit_code == 3
    assert result.error is not None
    assert result.error.code == "daemon_unreachable"
    assert "calli serve" in (result.error.hint or "")


async def test_missing_executable(tmp_path) -> None:
    result = await CalliCli(calli=str(tmp_path / "does-not-exist")).status()

    assert not result.ok
    assert result.error is not None
    assert result.error.code == "calli_not_found"
    assert "CALLI_CLI" in (result.error.hint or "")


async def test_timeout(make_calli) -> None:
    calli = make_calli(
        """
import time
time.sleep(5)
"""
    )
    result = await CalliCli(calli=calli, timeout=0.2).status()

    assert not result.ok
    assert result.error is not None
    assert result.error.code == "timeout"


async def test_usage_error_is_cli_error(make_calli) -> None:
    calli = make_calli(
        """
import sys
print("error: unexpected argument", file=sys.stderr)
sys.exit(2)
"""
    )
    result = await CalliCli(calli=calli).status()

    assert not result.ok
    assert result.error is not None
    assert result.error.code == "cli_error"
    assert "unexpected argument" in result.error.message


@pytest.mark.parametrize("command", ["answer", "hangup"])
async def test_answer_and_hangup(calli_ok: str, command: str) -> None:
    cli = CalliCli(calli=calli_ok)
    result = await (cli.answer() if command == "answer" else cli.hangup())

    assert result.ok
    assert result.data["call"]["id"] == "call-1"


def test_default_calli_uses_calli_cli(monkeypatch) -> None:
    monkeypatch.setenv("CALLI_CLI", "/opt/calli/bin/calli")
    monkeypatch.setenv("CALLI_PHONE", "/opt/calli/bin/phone")

    assert default_calli() == "/opt/calli/bin/calli"


def test_default_calli_falls_back_to_calliphone(monkeypatch) -> None:
    monkeypatch.delenv("CALLI_CLI", raising=False)
    monkeypatch.setenv("CALLI_PHONE", "/opt/calli/bin/phone")

    assert default_calli() == "/opt/calli/bin/phone"


def test_default_calli_is_call_command(monkeypatch) -> None:
    monkeypatch.delenv("CALLI_CLI", raising=False)
    monkeypatch.delenv("CALLI_PHONE", raising=False)

    assert default_calli() == "calli"
