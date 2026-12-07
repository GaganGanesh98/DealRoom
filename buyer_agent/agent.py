"""Buyer agent (Strands): turns rough questions into precise ones and asks the seller over A2A.

Run: python -m buyer_agent.agent "what's the debt situation?"
Needs the seller A2A server running (python -m seller_agent.a2a_server).
"""

import os
import sys
from pathlib import Path

from strands import Agent, tool
from strands.agent.a2a_agent import A2AAgent
from strands.models.litellm import LiteLLMModel

PROMPT = (Path(__file__).parents[1] / "prompts" / "buyer_refine.md").read_text(encoding="utf-8")


def build_buyer(model, seller: A2AAgent) -> Agent:
    @tool
    async def ask_seller(question: str) -> str:
        """Send one precise due-diligence question to the seller's agent and return its reply.

        Args:
            question: One precise question, e.g. "What was revenue in FY2025?"
        """
        result = await seller.invoke_async(question)
        return str(result)

    # callback_handler=None: do not stream the model's working to the terminal,
    # only the final report is printed by main().
    return Agent(model=model, system_prompt=PROMPT, tools=[ask_seller], callback_handler=None)


def main(rough_question: str) -> None:
    model = LiteLLMModel(
        model_id=os.environ.get("BUYER_MODEL", "groq/openai/gpt-oss-120b"),
        params={"temperature": 0},
    )
    seller = A2AAgent(endpoint=os.environ.get("SELLER_URL", "http://localhost:9001/"))
    result = build_buyer(model, seller)(rough_question)
    print(str(result))


if __name__ == "__main__":
    main(" ".join(sys.argv[1:]))
