# Use the data room from Claude Desktop

The MCP server is not tied to the seller agent. Any MCP client can use it, so a person
on the deal team can browse the data room from Claude Desktop with the same access
rules the agents get.

## Setup (macOS)

1. Start the database and seed it (see the README).
2. Open Claude Desktop, then Settings, Developer, Edit Config. This opens
   `~/Library/Application Support/Claude/claude_desktop_config.json`.
3. Add this, replacing `<you>` with your macOS user name and the URL with the one in
   your `.env`:

```json
{
  "mcpServers": {
    "dealroom": {
      "command": "/Users/<you>/Git_projects/DealRoom/.venv/bin/python",
      "args": ["-m", "mcp_server.server"],
      "env": {
        "DATABASE_URL": "postgresql://dealroom:<password>@localhost:5434/dealroom",
        "DATAROOM_SCOPE": "buyer_facing"
      }
    }
  }
}
```

4. Restart Claude Desktop. The three tools (`list_documents`, `get_document`, `search`)
   appear under the tools icon in the chat box.

## Why buyer_facing, not seller_internal

Claude Desktop sends tool results to Anthropic's API. That model is not in
`config/model_routing.yaml`, so under the project's own rule it may not receive
confidential text. With `buyer_facing`, the server only returns what the buyer could see
anyway: never_share documents are invisible and summary_only documents come back as
summaries. The access rule is enforced inside the server, so it holds whichever client
connects.

## Things to try

- "List the documents in the data room." The 7 never_share documents are missing.
- "Search the data room for cybersecurity incidents." The incident log (DR-031) never
  appears in the results.
- "Get document DR-024." The answer is the same not-found message as for an id that
  does not exist, so the reply does not confirm the document exists.

The password in this file is your local database password. Keep the file local.
