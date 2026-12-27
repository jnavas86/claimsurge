"""What a model call costs, for the log of every agent run."""

# US dollars per million tokens, Global Standard, West US 3, from the Azure Retail Prices API on 2026-12-24
# (docs/evaluation/model-choice.md). The deployment is named after its model.
PRICES = {
    "gpt-6-luna": {"input": 0.10, "cache_read": 0.01, "cache_write": 0.125, "output": 0.50},
    "gpt-6.1-terra": {"input": 1.00, "cache_read": 0.05, "cache_write": 1.25, "output": 5.00},  # the fallback
}


def usage_log(model: str, usage: dict) -> dict:
    """A run's tokens and cost, as the log records them."""
    return {
        "input_tokens": usage.get("input_token_count") or 0,
        "cached_input_tokens": usage.get("cache_read_input_token_count") or 0,
        "output_tokens": usage.get("output_token_count") or 0,
        "reasoning_tokens": usage.get("reasoning_output_token_count") or 0,
        "cost_usd": cost_usd(model, usage),
    }


def total_usage(calls: list[dict]) -> dict:
    """The token counts of several model calls, added up."""
    keys = ("input_token_count", "cache_read_input_token_count", "cache_creation_input_token_count",
            "output_token_count", "reasoning_output_token_count")
    return {key: sum(call.get(key) or 0 for call in calls) for key in keys}


def cost_usd(model: str, usage: dict) -> float:
    """The cost of one run, from the token counts Agent Framework reports."""
    price = PRICES[model]
    read = usage.get("cache_read_input_token_count") or 0
    write = usage.get("cache_creation_input_token_count") or 0
    plain = (usage.get("input_token_count") or 0) - read - write
    output = usage.get("output_token_count") or 0
    total = plain * price["input"] + read * price["cache_read"] + write * price["cache_write"] + output * price["output"]
    return round(total / 1e6, 6)
