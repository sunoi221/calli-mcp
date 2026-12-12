from __future__ import annotations

import pytest

from calli_mcp.calli import CalliCli


async def test_status_reads_json(phone_ok: str) -> None:
    result = await CalliCli(phone=phone_ok).status()

    assert result.ok
    assert result.data["backend"] == "mock"
    assert result.data["call"] is None
    assert result.error is None


async def test_devices_and_calls(phone_ok: str) -> None:
    cli = CalliCli(phone=phone_ok)

    devices = await cli.devices()
    assert devices.ok
    assert devices.data["devices"][0]["backend"] == "mock"

    calls = await cli.calls()
    assert calls.ok
    assert calls.data["calls"] == []


async def test_dial_passes_number_and_yes(phone_ok: str) -> None:
    result = await CalliCli(phone=phone_ok).dial("+819012345678")

    assert result.ok
    assert result.data["call"]["number"] == "+819012345678"
    assert result.data["call"]["state"] == "dialing"


async def test_socket_is_passed_through(phone_ok: str) -> None:
    # The fake script ignores --socket, but the CLI must still receive it.
    result = await CalliCli(phone=phone_ok, socket="/tmp/calli-test.sock").status()
    assert result.ok


async def test_cli_error_json_is_structured(phone_error: str) -> None:
    result = await CalliCli(phone=phone_error).status()

    assert not result.ok
    assert result.exit_code == 1
    assert result.error is not None
    assert result.error.code == "busy"
    assert result.error.hint == "hang up the current call first: `phone hangup`"


async def test_daemon_unreachable_exit_code(make_phone) -> None:
    phone = make_phone(
        """
import sys
print("cannot reach phoned on /tmp/calli/phoned.sock", file=sys.stderr)
sys.exit(3)
"""
    )
    result = await CalliCli(phone=phone).status()

    assert not result.ok
    assert result.exit_code == 3
    assert result.error is not None
    assert result.error.code == "daemon_unreachable"
    assert "phone serve" in (result.error.hint or "")


async def test_missing_executable(tmp_path) -> None:
    result = await CalliCli(phone=str(tmp_path / "does-not-exist")).status()

    assert not result.ok
    assert result.error is not None
    assert result.error.code == "phone_not_found"
    assert "CALLI_PHONE" in (result.error.hint or "")


async def test_timeout(make_phone) -> None:
    phone = make_phone(
        """
import time
time.sleep(5)
"""
    )
    result = await CalliCli(phone=phone, timeout=0.2).status()

    assert not result.ok
    assert result.error is not None
    assert result.error.code == "timeout"


async def test_usage_error_is_cli_error(make_phone) -> None:
    phone = make_phone(
        """
import sys
print("error: unexpected argument", file=sys.stderr)
sys.exit(2)
"""
    )
    result = await CalliCli(phone=phone).status()

    assert not result.ok
    assert result.error is not None
    assert result.error.code == "cli_error"
    assert "unexpected argument" in result.error.message


@pytest.mark.parametrize("command", ["answer", "hangup"])
async def test_answer_and_hangup(phone_ok: str, command: str) -> None:
    cli = CalliCli(phone=phone_ok)
    result = await (cli.answer() if command == "answer" else cli.hangup())

    assert result.ok
    assert result.data["call"]["id"] == "call-1"
