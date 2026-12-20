# MedAssist MCP server

Stdio MCP server for Claude Desktop / Cursor. Connects with **`MCP_DATABASE_URL`** only (`mcp_user` role).

## Prerequisites

1. `alembic upgrade head` (creates `mcp_user`).
2. `.env` includes `MCP_DATABASE_URL=postgresql+psycopg://mcp_user:mcp-demo-password@localhost:5433/medassist`
3. Install MCP SDK: `cd backend && uv sync --group dev` (or `pip install mcp`), or `cd mcp_server && uv sync` if you use uv.

## Run (Inspector)

```bash
cd mcp_server
npx @modelcontextprotocol/inspector python server.py
# or: ../backend/.venv/bin/python server.py
```

You should see four tools: `list_tasks`, `get_task_cost`, `create_automation_ticket`, `search_docs`.

## Claude Desktop (local only — do not commit)

Add to `claude_desktop_config.json`:

```json
{
  "mcpServers": {
    "medassist": {
      "command": "uv",
      "args": ["run", "python", "/ABSOLUTE/PATH/MedAssist/mcp_server/server.py"],
      "env": {
        "MCP_DATABASE_URL": "postgresql+psycopg://mcp_user:mcp-demo-password@localhost:5433/medassist",
        "EMBEDDING_PROVIDER": "gemini",
        "CHAT_PROVIDER": "gemini",
        "GEMINI_API_KEY": "",
        "EMBEDDINGS_BASE_URL": "http://localhost:11434",
        "DATABASE_URL": "postgresql+psycopg://medassist:CHANGE_ME@localhost:5433/medassist",
        "JWT_SECRET": "local-mcp-only-not-used-for-auth"
      }
    }
  }
}
```

`DATABASE_URL` / `JWT_SECRET` are required by shared settings when `search_docs` loads embeddings config; values are not used for MCP DB access.

## Tests

```bash
cd backend && pytest tests/ -k mcp -q
```