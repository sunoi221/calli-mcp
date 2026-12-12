"""Command line entry point for the calli MCP example adapter.

Run without arguments to serve MCP over stdio (what MCP clients spawn).
`--check` runs `calli status` once for a quick smoke test.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import logging
import os
import sys

from . import __version__
from .calli import DEFAULT_TIMEOUT, CalliCli, default_calli
from .server import DIAL_ENV, create_server, dial_allowed

log = logging.getLogger("calli_mcp")


def main(argv: list[str] | None = None) -> int:
    parser = _parser()
    args = parser.parse_args(argv)

    if args.check:
        return asyncio.run(_check(args))

    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.INFO,
        stream=sys.stderr,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
        datefmt="%H:%M:%S",
    )
    cli = CalliCli(calli=args.calli, socket=args.socket, timeout=args.timeout)
    allow_dial = True if args.allow_dial else None
    server = create_server(cli, allow_dial=allow_dial)
    try:
        server.run("stdio")
    except KeyboardInterrupt:
        return 130
    except Exception as error:  # noqa: BLE001 - top-level reporting
        log.error("%s", error)
        return 1
    return 0


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="calli-mcp",
        description=(
            "Expose the calli CLI as MCP tools over stdio. "
            "This is an example adapter, not part of calli."
        ),
        epilog=(
            "With no arguments this starts the MCP server on stdin/stdout. "
            "Use `calli-mcp --check` to verify the CLI before wiring it into "
            "an MCP client."
        ),
    )
    parser.add_argument("--version", action="version", version=__version__)
    parser.add_argument(
        "--check",
        action="store_true",
        help="run `calli status` once and exit (smoke test, no MCP client)",
    )
    parser.add_argument(
        "--calli",
        "--phone",
        dest="calli",
        metavar="PATH",
        default=default_calli(),
        help=(
            "path to the calli binary (default: CALLI_CLI or `calli`; "
            "`--phone` is a deprecated alias)"
        ),
    )
    parser.add_argument(
        "--socket",
        default=os.environ.get("CALLI_SOCKET"),
        help="phoned Unix socket, passed through as `calli --socket` "
        "(default: CALLI_SOCKET or calli's own default)",
    )
    parser.add_argument(
        "--timeout",
        type=float,
        default=DEFAULT_TIMEOUT,
        help=f"seconds to wait for each `calli` call (default: {DEFAULT_TIMEOUT:.0f})",
    )
    parser.add_argument(
        "--allow-dial",
        action="store_true",
        help=f"enable calli_dial without setting {DIAL_ENV}=1",
    )
    parser.add_argument(
        "-v", "--verbose", action="store_true", help="debug logging (stderr)"
    )
    return parser


async def _check(args: argparse.Namespace) -> int:
    cli = CalliCli(calli=args.calli, socket=args.socket, timeout=args.timeout)
    enabled = dial_allowed(True if args.allow_dial else None)
    print(f"calli:  {cli.calli}")
    print(f"socket: {cli.socket or '(calli default)'}")
    print(
        f"dial:   {'enabled' if enabled else 'disabled (' + DIAL_ENV + '=1 to enable)'}"
    )

    result = await cli.status()
    if not result.ok:
        error = result.error
        assert error is not None
        print(f"error[{error.code}]: {error.message}", file=sys.stderr)
        if error.hint:
            print(f"hint: {error.hint}", file=sys.stderr)
        return 1

    print("status:")
    print(json.dumps(result.data, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())
