"""Calling the model and getting back data the code can trust."""

import os
import time
from collections.abc import Callable
from typing import Literal

from pydantic import BaseModel, Field, ValidationError

# Takes chat messages, returns the model's raw text. Swappable in tests.
ChatFn = Callable[[list[dict]], str]

DEFAULT_MODEL = "groq/openai/gpt-oss-120b"


def selected_model() -> str:
    """The seller model for this run: SELLER_MODEL, else the default."""
    return os.environ.get("SELLER_MODEL", DEFAULT_MODEL)


class DraftAnswer(BaseModel):
    answer: str = Field(min_length=1)
    citations: list[str]
    confidence: Literal["high", "low"]
    touches_financials: bool


def litellm_chat(model: str | None = None, meter: list[dict] | None = None) -> ChatFn:
    """Real model through LiteLLM. Model name from SELLER_MODEL, e.g. groq/openai/gpt-oss-120b.
    If `meter` is a list, each successful call appends its seconds, tokens and cost."""
    import litellm

    chosen = model or selected_model()

    def chat(messages: list[dict]) -> str:
        # Free tiers cap tokens per minute. Wait for the window to reset instead of failing.
        for attempt in range(8):
            try:
                started = time.perf_counter()
                response = litellm.completion(
                    model=chosen,
                    messages=messages,
                    temperature=0,
                    response_format={"type": "json_object"},
                )
                if meter is not None:
                    meter.append(_usage(litellm, response, time.perf_counter() - started))
                return response.choices[0].message.content
            except litellm.RateLimitError:
                if attempt == 7:
                    raise
                time.sleep(min(10 * (attempt + 1), 60))
        raise AssertionError("unreachable")

    return chat


def _usage(litellm, response, seconds: float) -> dict:
    try:
        cost = litellm.completion_cost(completion_response=response)
    except Exception:  # model missing from LiteLLM's price list
        cost = None
    usage = response.usage
    return {"seconds": seconds, "prompt_tokens": usage.prompt_tokens,
            "completion_tokens": usage.completion_tokens, "cost_usd": cost}


def complete_json(chat: ChatFn, messages: list[dict], schema: type[BaseModel]) -> BaseModel:
    """Ask for JSON; if it does not fit the schema, show the model its error once."""
    messages = list(messages)
    for _ in range(2):
        raw = chat(messages)
        try:
            return schema.model_validate_json(raw)
        except ValidationError as error:
            messages += [
                {"role": "assistant", "content": raw},
                {"role": "user", "content": f"Invalid JSON for the schema: {error}. Fix it."},
            ]
    raise RuntimeError("model returned invalid JSON twice")
