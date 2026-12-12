# Third-party notices

This project is Apache-2.0. It does not vendor or copy the libraries below;
they are installed separately and used as runtime dependencies.

| Package | License | Use |
|---|---|---|
| `mcp` | MIT | Model Context Protocol server SDK (stdio transport, tool registration) |

The `mcp` package pulls in further transitive dependencies (for example
`pydantic`, `anyio`, `starlette`); see the installed distribution metadata for
their licenses. This project does not copy or modify their source.

License text and source:

- https://github.com/modelcontextprotocol/python-sdk
