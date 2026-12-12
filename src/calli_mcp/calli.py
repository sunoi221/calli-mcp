"""Run the calli CLI and parse its JSON output.

The adapter deliberately treats `calli` as a black box:

    calli --json <command> [args...]

This keeps the example independent of calli's Rust crates and control
protocol. The public contract used here is only the documented CLI in calli's
README and `docs/protocol.md` (`--json`, exit codes, error JSON).
"""

from __future__ import annotations

import asyncio
import json
import os
from dataclasses import dataclass
from typing import Any

DEFAULT_TIMEOUT = 30.0
EXIT_ERROR = 1
EXIT_CONNECT = 3


@dataclass(frozen=True)
class CalliError:
    """A failure reported by the CLI or by the adapter itself."""

    code: str
    message: str
    hint: str | None = None


@dataclass(frozen=True)
class CalliResult:
    """Outcome of one `calli` invocation."""

    ok: bool
    data: Any
    error: CalliError | None
    exit_code: int
    stderr: str


def default_calli() -> str:
    """Executable name to run (override with `CALLI_CLI`).

    `CALLI_PHONE` is still accepted as a deprecated fallback from before the
    CLI was renamed from `phone` to `calli`.
    """
    return os.environ.get("CALLI_CLI") or os.environ.get("CALLI_PHONE") or "calli"


class CalliCli:
    """Asynchronous wrapper around the `calli` executable."""

    def __init__(
        self,
        calli: str | None = None,
        socket: str | None = None,
        timeout: float = DEFAULT_TIMEOUT,
    ) -> None:
        self.calli = calli or default_calli()
        self.socket = socket or None
        self.timeout = timeout

    async def status(self) -> CalliResult:
        return await self.run("status")

    async def devices(self) -> CalliResult:
        return await self.run("devices")

    async def calls(self) -> CalliResult:
        return await self.run("calls")

    async def dial(self, number: str) -> CalliResult:
        # The CLI refuses to dial without confirmation when stdin is not a TTY.
        # The MCP client's tool-approval prompt is the human confirmation gate.
        return await self.run("dial", number, "--yes")

    async def answer(self) -> CalliResult:
        return await self.run("answer")

    async def hangup(self) -> CalliResult:
        return await self.run("hangup")

    async def run(self, *args: str) -> CalliResult:
        """Invoke `calli --json ...` once and normalize the result."""
        command = [self.calli, "--json"]
        if self.socket:
            command += ["--socket", self.socket]
        command += list(args)

        try:
            process = await asyncio.create_subprocess_exec(
                *command,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )
        except FileNotFoundError:
            return _failure(
                "calli_not_found",
                f"cannot run `{self.calli}`: executable not found",
                hint=(
                    "install calli and put `calli` on PATH, or set CALLI_CLI "
                    "to the binary (for example "
                    "/path/to/calli/target/release/calli)"
                ),
            )
        except OSError as error:
            return _failure(
                "calli_not_found",
                f"cannot run `{self.calli}`: {error}",
                hint="set CALLI_CLI to the calli binary",
            )

        try:
            stdout, stderr = await asyncio.wait_for(
                process.communicate(), timeout=self.timeout
            )
        except TimeoutError:
            process.kill()
            await process.wait()
            return _failure(
                "timeout",
                f"`{self.calli}` did not answer within {self.timeout:.1f}s",
                hint="check that phoned is responsive (`calli status`)",
            )

        stderr_text = stderr.decode("utf-8", errors="replace").strip()
        stdout_text = stdout.decode("utf-8", errors="replace").strip()

        payload: Any = _parse_json(stdout_text)
        if process.returncode == 0 and payload is not None:
            return CalliResult(
                ok=True,
                data=payload,
                error=None,
                exit_code=0,
                stderr=stderr_text,
            )

        # `calli --json` prints {"ok":false,"error":{...}} on command failures.
        if isinstance(payload, dict) and payload.get("ok") is False:
            error = payload.get("error") or {}
            return _failure(
                str(error.get("code", "cli_error")),
                str(error.get("message", "`calli` reported an error")),
                hint=_optional_str(error.get("hint")),
                exit_code=process.returncode,
                stderr=stderr_text,
            )

        if process.returncode == EXIT_CONNECT:
            return _failure(
                "daemon_unreachable",
                stderr_text or "cannot reach phoned",
                hint="start the daemon with `calli serve` or `phoned`",
                exit_code=process.returncode,
                stderr=stderr_text,
            )

        detail = (
            stderr_text or stdout_text or f"`calli` exited with {process.returncode}"
        )
        return _failure(
            "cli_error",
            detail,
            hint="run `calli-mcp check` (or `calli status`) to debug",
            exit_code=process.returncode,
            stderr=stderr_text,
        )


def _parse_json(text: str) -> Any:
    if not text:
        return None
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        return None


def _optional_str(value: Any) -> str | None:
    return value if isinstance(value, str) else None


def _failure(
    code: str,
    message: str,
    *,
    hint: str | None = None,
    exit_code: int = EXIT_ERROR,
    stderr: str = "",
) -> CalliResult:
    return CalliResult(
        ok=False,
        data=None,
        error=CalliError(code=code, message=message, hint=hint),
        exit_code=exit_code,
        stderr=stderr,
    )
