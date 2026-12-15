# calli-mcp

**English** | [日本語](README.ja.md)

A minimal **example adapter** that exposes the [`calli`](https://github.com/sunoi221/calli)
CLI as **MCP (Model Context Protocol) tools**.

> **Important: this is not calli itself.**
> calli is the general-purpose tool that makes a real phone line usable from a
> CLI / local API. This project is one example of using that CLI from an AI
> agent, and it is maintained separately. It does not depend on calli's Rust
> crates or control protocol; it only invokes the public
> `calli --json <command>` CLI as a subprocess.
>
> Whether MCP support belongs in calli's core, or whether MCP and the CLI should
> be merged into one project, is **undecided**.

> **Status: experimental (MVP)**
> It runs as an MCP stdio server and exposes `status` / `devices` / `calls` /
> `dial` / `answer` / `hangup` as tools. Outgoing calls have been verified from
> Claude Code against a real phone over HFP (Debian, Android 10). Incoming
> calls, answering and call audio are not verified through MCP. The automated
> tests use only a mock daemon and a fake CLI.

## Architecture

```text
MCP client (Claude Code / Claude Desktop / OpenCode, ...)
        │  MCP over stdio (JSON-RPC)
        ▼
   calli-mcp  ──subprocess──▶  calli --json status|devices|calls|dial|...
                                      │ Unix socket
                                      ▼
                                   phoned ──▶ backend (mock / hfp)
```

- The only boundary to upstream is **`calli`'s JSON output**.
- The `calli` path is set with `--calli` or `CALLI_CLI`.
- `--phone` and `CALLI_PHONE` are still accepted as deprecated aliases for
  configurations written before calli renamed its CLI.
- The socket is set with `--socket` or `CALLI_SOCKET` (calli's defaults also
  apply).
- All logs go to stderr. stdout is reserved for MCP JSON-RPC.

## Tools

| Tool | Description | Kind |
|---|---|---|
| `calli_status` | Daemon, backend and current call | read |
| `calli_devices` | Connected devices | read |
| `calli_calls` | Call list (at most one today) | read |
| `calli_dial` | Place a call (`number` required) | **billable / real call** |
| `calli_answer` | Answer an incoming call | state change |
| `calli_hangup` | Hang up | state change |

Calling `calli_status` first tells you whether the daemon is running and which
backend it uses.

### Dialing

`calli_dial` can **place a real, billable call**, so it is disabled by default.
Enable it on the server side with either:

```sh
# option 1: environment variable
CALLI_MCP_ALLOW_DIAL=1 calli-mcp

# option 2: startup flag
calli-mcp --allow-dial
```

Before enabling it, turn on **tool-call approval** in your MCP client. The
`calli` CLI refuses to dial without `--yes` in non-interactive environments;
this adapter treats the MCP client's approval as human confirmation and passes
`--yes`.

## Requirements

- calli side
  - the `calli` binary (build it with `cargo build --release`, for example)
  - `phoned` running (`calli serve` or `phoned`)
  - for real calls, an HFP backend and a paired smartphone
- this project
  - Python 3.11 or newer
  - [uv](https://docs.astral.sh/uv/) (recommended) or pip

## Install

```sh
cd path/to/calli-mcp
uv sync --extra dev
```

With pip:

```sh
python3 -m venv .venv
. .venv/bin/activate
pip install -e '.[dev]'
```

## Preparing calli

In the calli repository:

```sh
cd path/to/calli
cargo build --release

# try with the mock backend
./target/release/callid --backend mock

# use a real phone over HFP
./target/release/callid --backend hfp
```

## Checking the setup

Before wiring up an MCP client, confirm that the `calli` CLI is reachable:

```sh
cd path/to/calli-mcp

CALLI_CLI=/path/to/calli/target/release/calli \
CALLI_SOCKET=/run/user/1000/calli/phoned.sock \
uv run calli-mcp --check
```

Example output:

```text
calli:  /path/to/calli/target/release/calli
socket: /run/user/1000/calli/phoned.sock
dial:   disabled (CALLI_MCP_ALLOW_DIAL=1 to enable)
status:
{
  "daemon_version": "0.1.0",
  "protocol_version": 2,
  "backend": "mock",
  "call": null
}
```

If `CALLI_SOCKET` is omitted, calli's default socket is used
(`$XDG_RUNTIME_DIR/calli/phoned.sock`, otherwise
`/tmp/calli-<uid>/phoned.sock`).

## MCP client configuration

Both examples start the server over **stdio**. Point `command` at the
`.venv/bin/calli-mcp` created by `uv sync`.

### OpenCode

`opencode.json` (project config) or the global config:

```json
{
  "$schema": "https://opencode.ai/config.json",
  "mcp": {
    "calli": {
      "type": "local",
      "command": [
        "/path/to/calli-mcp/.venv/bin/calli-mcp",
        "--calli",
        "/path/to/calli/target/release/calli"
      ],
      "enabled": true,
      "environment": {
        "CALLI_SOCKET": "/run/user/1000/calli/phoned.sock"
      }
    }
  }
}
```

### Claude Desktop

`claude_desktop_config.json`:

```json
{
  "mcpServers": {
    "calli": {
      "command": "/path/to/calli-mcp/.venv/bin/calli-mcp",
      "args": [
        "--calli",
        "/path/to/calli/target/release/calli"
      ],
      "env": {
        "CALLI_SOCKET": "/run/user/1000/calli/phoned.sock"
      }
    }
  }
}
```

### Other stdio clients

Configure them to start:

```sh
/path/to/calli-mcp/.venv/bin/calli-mcp \
  --calli /path/to/calli/target/release/calli
```

You can also pass `CALLI_SOCKET` / `CALLI_CLI` as environment variables.

## Design boundary

- It does not use calli's Rust crates, `calli-core` types, or the Unix socket
  protocol directly.
- It only uses `calli`'s public CLI and `--json` output. It is also a test of
  whether calli's CLI is genuinely reusable from other languages and separate
  projects.
- As a result it is insulated from calli's internal changes, but it does follow
  changes to the CLI's JSON shape. That shape is documented in calli's
  `docs/protocol.md`.
- It follows calli's design principle that adapters can be separate processes in
  separate languages.

## Verification

Hardware verification is manual and uses only test numbers. No device
identifiers or phone numbers are recorded here.

| Date | Environment | What | Result |
|---|---|---|---|
| 2026-12-15 | Debian (x86_64), Android 10 device over HFP, Claude Code | `calli_dial` from Claude Code to a test number | A real call was placed to the test number. Other MCP tools, answering and call audio were not part of this test |

The automated tests below do not need hardware; they record the cases checked
with a mock daemon and a fake CLI.

## Not implemented / limitations

- `calli watch` event subscription is not supported. Each MCP tool call is a
  short, self-contained operation.
- Call audio (the `calli audio` WebSocket) is not handled through MCP.
- MCP resources and prompts are not implemented (tools only).
- There is no authentication; it assumes local stdio.
- One call at a time, like calli.
- It returns `calli`'s JSON as-is, so it must follow schema changes on the calli
  side.
- Outgoing calls through `calli_dial` have been verified on a real phone over
  HFP. Incoming calls, answering and call audio through MCP are unverified. See
  [Verification](#verification) and calli's `docs/PROGRESS.md` for calli's own
  verification status.

## Future direction (undecided)

Whether MCP support belongs in calli's core is undecided. Possible futures:

- keep this repository as an independent adapter
- import it into calli's `adapters/` as an example
- integrate the MCP server into calli's binary (for example `calli mcp`)

For now the core stays a general-purpose CLI and MCP stays a separate example.

## Tests

```sh
uv run --extra dev pytest
```

The tests need neither hardware nor a real daemon. They create a fake `calli`
script in a temporary directory and check CLI output parsing plus MCP tool
registration and invocation.

## Contributing

Contributions are welcome in English or Japanese. Please read calli's
[CONTRIBUTING.md](https://github.com/sunoi221/calli/blob/main/CONTRIBUTING.md) for
the shared policies (licensing, documentation languages, and never committing
credentials or personal data).

## License

Apache-2.0 (see `LICENSE`).

Main runtime dependency:

| Dependency | License |
|---|---|
| `mcp` (Python SDK) | MIT |

See `THIRD_PARTY_NOTICES.md` for details.
