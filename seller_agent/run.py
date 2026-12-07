"""Ask the seller agent one question from the command line.

Usage: python -m seller_agent.run "What was revenue in FY2025?"
Needs DATABASE_URL and GROQ_API_KEY in the environment (see .env.example).
"""

import asyncio
import json
import os
import sys

from mcp import Client, StdioServerParameters

from seller_agent.dataroom import DataRoom
from seller_agent.graph import build_graph
from seller_agent.llm import litellm_chat


async def main(question: str) -> None:
    # The data room runs as its own process with a buyer-facing scope the agent cannot change.
    server = StdioServerParameters(
        command=sys.executable,
        args=["-m", "mcp_server.server"],
        env={**os.environ, "DATAROOM_SCOPE": "buyer_facing"},
    )
    async with Client(server) as client:
        graph = build_graph(DataRoom(client), litellm_chat())
        state = await graph.ainvoke({"question": question})
    print(json.dumps({k: state[k] for k in
                      ("answer", "citations", "status", "approvers", "reasons", "redactions")},
                     indent=2))


if __name__ == "__main__":
    asyncio.run(main(" ".join(sys.argv[1:])))
