# Peyk MCP

Peyk exposes four read-only tools over local MCP stdio. Codex starts `peyk-mcp` when it needs it. The server works without a terminal window, HTTP listener, or background service.

For live data, sign in once with Peyk on the same Windows account. The official wheel includes Peyk's Telegram app credentials. A source checkout can use API credentials already saved by Peyk. The MCP server reuses Peyk's encrypted session and proxy configuration. Each live call holds Peyk's account lock while it is connected, so close the terminal client before requesting Telegram data. The session is released again when the call ends.

## Install and register

Install the `mcp` extra from the checkout with `uv sync --locked --extra mcp`. Then run this once from the checkout in PowerShell.

```powershell
$peykMcp = (Resolve-Path .\.venv\Scripts\peyk-mcp.exe).Path
codex mcp add peyk -- $peykMcp
```

For an MCP-enabled wheel, install it with `uv tool install --from <path-to-peyk-wheel> "peyk[mcp]"` and point Codex at the installed `peyk-mcp` executable. Start a new Codex thread and ask it to call the `status` tool on the `peyk` server. The status reports whether the session file exists. Call `list_chats` to verify live access.

## Tools

| Tool | Returns |
| --- | --- |
| `status` | Server mode and presence of a local session |
| `list_chats` | Recent chat metadata and IDs |
| `get_chat_history` | Messages in one chat with a cursor for older pages |
| `search_messages` | Message matches, optionally scoped to one chat |

History and search can return private Telegram text to Codex. The tools do not send messages, download files, or mark chats as read. Use `--demo` to exercise all four tools with fictional data.

```powershell
codex mcp add peyk-demo -- $peykMcp --demo
uv run --extra mcp pytest tests/test_mcp.py
```
