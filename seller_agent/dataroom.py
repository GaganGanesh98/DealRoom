"""The seller agent's only way to read documents: the data room MCP server."""

from mcp import Client


class DataRoom:
    def __init__(self, client: Client) -> None:
        self._client = client  # an open MCP client, scope fixed by the server process

    async def search(self, query: str, limit: int = 5) -> list[dict]:
        """The best matching chunks, each with id, document_id, title, access_level,
        content_kind, location and content."""
        result = await self._client.call_tool("search", {"query": query, "limit": limit})
        return result.structured_content["result"]
