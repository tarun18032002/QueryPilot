from __future__ import annotations

from copy import deepcopy
from typing import Any


# USD prices per 1M tokens (standard / prompt-caching).
# Override via LLM_INPUT_COST_PER_1M / LLM_OUTPUT_COST_PER_1M
# or LLM_CACHED_INPUT_COST_PER_1M when the model is unknown.
DEFAULT_MODEL_PRICES: dict[str, dict[str, float]] = {
    # GPT-6 family
    "gpt-6.2-astra": {
        "input": 8.00,
        "output": 40.00,
        "cached_input": 0.40,
    },
    "gpt-6.2-sol": {
        "input": 2.00,
        "output": 10.00,
        "cached_input": 0.10,
    },
    "gpt-6-astra": {
        "input": 10.00,
        "output": 50.00,
        "cached_input": 1.00,
    },
    "gpt-6.1-sol": {
        "input": 2.00,
        "output": 10.00,
        "cached_input": 0.10,
    },
    "gpt-6.1-terra": {
        "input": 1.00,
        "output": 5.00,
        "cached_input": 0.05,
    },
    "gpt-6-luna": {
        "input": 0.10,
        "output": 0.50,
        "cached_input": 0.01,
    },
    "gpt-6-sol": {
        "input": 2.00,
        "output": 10.00,
        "cached_input": 0.20,
    },
    # GPT-5.6 / 5.5 / 5.4
    "gpt-5.6-sol": {
        "input": 5.00,
        "output": 30.00,
        "cached_input": 0.50,
    },
    "gpt-5.6-terra": {
        "input": 2.00,
        "output": 12.00,
        "cached_input": 0.20,
    },
    "gpt-5.6-luna": {
        "input": 0.20,
        "output": 1.20,
        "cached_input": 0.02,
    },
    "gpt-5.5-pro": {
        "input": 30.00,
        "output": 180.00,
        "cached_input": 30.00,
    },
    "gpt-5.5": {
        "input": 5.00,
        "output": 30.00,
        "cached_input": 0.50,
    },
    "gpt-5.4-pro": {
        "input": 30.00,
        "output": 180.00,
        "cached_input": 30.00,
    },
    "gpt-5.4-mini": {
        "input": 0.75,
        "output": 4.50,
        "cached_input": 0.075,
    },
    "gpt-5.4-nano": {
        "input": 0.20,
        "output": 1.25,
        "cached_input": 0.02,
    },
    "gpt-5.4": {
        "input": 2.50,
        "output": 15.00,
        "cached_input": 0.25,
    },
    "gpt-5.2-pro": {
        "input": 21.00,
        "output": 168.00,
        "cached_input": 21.00,
    },
    "gpt-5.2": {
        "input": 1.75,
        "output": 14.00,
        "cached_input": 0.175,
    },
    "gpt-5.1": {
        "input": 1.25,
        "output": 10.00,
        "cached_input": 0.125,
    },
    "gpt-5-pro": {
        "input": 15.00,
        "output": 120.00,
        "cached_input": 15.00,
    },
    "gpt-5-mini": {
        "input": 0.25,
        "output": 2.00,
        "cached_input": 0.025,
    },
    "gpt-5-nano": {
        "input": 0.05,
        "output": 0.40,
        "cached_input": 0.005,
    },
    "gpt-5": {
        "input": 1.25,
        "output": 10.00,
        "cached_input": 0.125,
    },
    # Older / deprecated
    "gpt-4.1-mini": {
        "input": 0.40,
        "output": 1.60,
        "cached_input": 0.10,
    },
    "gpt-4.1": {
        "input": 2.00,
        "output": 8.00,
        "cached_input": 0.50,
    },
    "gpt-4o-mini": {
        "input": 0.15,
        "output": 0.60,
        "cached_input": 0.075,
    },
    "gpt-4o": {
        "input": 2.50,
        "output": 10.00,
        "cached_input": 1.25,
    },
    "o3-pro": {
        "input": 20.00,
        "output": 80.00,
        "cached_input": 20.00,
    },
    "o3": {
        "input": 2.00,
        "output": 8.00,
        "cached_input": 0.50,
    },
}


def empty_usage_summary() -> dict[str, Any]:
    return {
        "input_tokens": 0,
        "output_tokens": 0,
        "cached_input_tokens": 0,
        "total_tokens": 0,
        "estimated_cost_usd": 0.0,
        "by_model": {},
    }


def _lookup_price(
    model_name: str,
    default_input: float,
    default_output: float,
    default_cached_input: float,
) -> tuple[float, float, float]:
    """Resolve per-1M input/output/cached-input prices."""

    normalized = (model_name or "").lower().strip()

    # Longest match first so gpt-6.1-terra beats gpt-6, etc.
    for known, prices in sorted(
        DEFAULT_MODEL_PRICES.items(),
        key=lambda item: len(item[0]),
        reverse=True,
    ):
        if (
            normalized == known
            or normalized.startswith(known)
            or known in normalized
        ):
            return (
                prices["input"],
                prices["output"],
                prices.get(
                    "cached_input",
                    prices["input"],
                ),
            )

    return (
        default_input,
        default_output,
        default_cached_input,
    )


def _cached_input_tokens(usage: dict[str, Any]) -> int:
    details = usage.get("input_token_details") or {}
    return int(
        details.get("cache_read")
        or details.get("cached_tokens")
        or usage.get("cached_input_tokens")
        or 0
    )


def estimate_cost_usd(
    input_tokens: int,
    output_tokens: int,
    input_price_per_1m: float,
    output_price_per_1m: float,
    cached_input_tokens: int = 0,
    cached_input_price_per_1m: float | None = None,
) -> float:
    billable_input = max(input_tokens - cached_input_tokens, 0)

    cached_rate = (
        cached_input_price_per_1m
        if cached_input_price_per_1m is not None
        else input_price_per_1m
    )

    return (
        (billable_input / 1_000_000) * input_price_per_1m
        + (cached_input_tokens / 1_000_000) * cached_rate
        + (output_tokens / 1_000_000) * output_price_per_1m
    )


def summarize_usage(
    usage_metadata: dict[str, Any] | None,
    *,
    default_input_price_per_1m: float,
    default_output_price_per_1m: float,
    default_cached_input_price_per_1m: float | None = None,
) -> dict[str, Any]:
    """
    Convert LangChain UsageMetadataCallbackHandler.usage_metadata
    into a flat summary with estimated USD cost.
    """

    summary = empty_usage_summary()

    if not usage_metadata:
        return summary

    if default_cached_input_price_per_1m is None:
        default_cached_input_price_per_1m = (
            default_input_price_per_1m * 0.1
        )

    by_model: dict[str, Any] = {}

    for model_name, usage in usage_metadata.items():

        input_tokens = int(usage.get("input_tokens") or 0)
        output_tokens = int(usage.get("output_tokens") or 0)
        cached_tokens = _cached_input_tokens(usage)
        total_tokens = int(
            usage.get("total_tokens")
            or (input_tokens + output_tokens)
        )

        input_price, output_price, cached_price = (
            _lookup_price(
                model_name,
                default_input_price_per_1m,
                default_output_price_per_1m,
                default_cached_input_price_per_1m,
            )
        )

        cost = estimate_cost_usd(
            input_tokens,
            output_tokens,
            input_price,
            output_price,
            cached_input_tokens=cached_tokens,
            cached_input_price_per_1m=cached_price,
        )

        by_model[model_name] = {
            "input_tokens": input_tokens,
            "output_tokens": output_tokens,
            "cached_input_tokens": cached_tokens,
            "total_tokens": total_tokens,
            "estimated_cost_usd": round(cost, 6),
            "input_price_per_1m": input_price,
            "output_price_per_1m": output_price,
            "cached_input_price_per_1m": cached_price,
        }

        summary["input_tokens"] += input_tokens
        summary["output_tokens"] += output_tokens
        summary["cached_input_tokens"] += cached_tokens
        summary["total_tokens"] += total_tokens
        summary["estimated_cost_usd"] += cost

    summary["estimated_cost_usd"] = round(
        summary["estimated_cost_usd"],
        6,
    )
    summary["by_model"] = by_model

    return summary


def add_usage_summaries(
    left: dict[str, Any] | None,
    right: dict[str, Any] | None,
) -> dict[str, Any]:
    """Accumulate two usage summaries (e.g. turn into conversation)."""

    total = empty_usage_summary()
    left = left or empty_usage_summary()
    right = right or empty_usage_summary()

    for key in (
        "input_tokens",
        "output_tokens",
        "cached_input_tokens",
        "total_tokens",
    ):
        total[key] = left.get(key, 0) + right.get(key, 0)

    total["estimated_cost_usd"] = round(
        left.get("estimated_cost_usd", 0.0)
        + right.get("estimated_cost_usd", 0.0),
        6,
    )

    by_model = deepcopy(left.get("by_model") or {})

    for model_name, usage in (
        right.get("by_model") or {}
    ).items():

        if model_name not in by_model:
            by_model[model_name] = dict(usage)
            continue

        existing = by_model[model_name]

        for key in (
            "input_tokens",
            "output_tokens",
            "cached_input_tokens",
            "total_tokens",
        ):
            existing[key] = (
                existing.get(key, 0)
                + usage.get(key, 0)
            )

        existing["estimated_cost_usd"] = round(
            existing.get("estimated_cost_usd", 0.0)
            + usage.get("estimated_cost_usd", 0.0),
            6,
        )

    total["by_model"] = by_model
    return total


def format_usage_lines(
    usage: dict[str, Any],
    *,
    title: str = "TOKEN USAGE",
) -> list[str]:
    """Build printable lines for CLI display."""

    lines = [
        f"\n{'=' * 15} {title} {'=' * 15}",
        (
            f"{'Input tokens':<25}: "
            f"{usage.get('input_tokens', 0):,}"
        ),
        (
            f"{'Cached input tokens':<25}: "
            f"{usage.get('cached_input_tokens', 0):,}"
        ),
        (
            f"{'Output tokens':<25}: "
            f"{usage.get('output_tokens', 0):,}"
        ),
        (
            f"{'Total tokens':<25}: "
            f"{usage.get('total_tokens', 0):,}"
        ),
        (
            f"{'Estimated cost (USD)':<25}: "
            f"${usage.get('estimated_cost_usd', 0.0):.6f}"
        ),
    ]

    by_model = usage.get("by_model") or {}

    if by_model:

        lines.append("\nBy model:")

        for model_name, model_usage in by_model.items():

            lines.append(
                f"- {model_name}: "
                f"{model_usage.get('total_tokens', 0):,} tokens "
                f"(${model_usage.get('estimated_cost_usd', 0.0):.6f})"
            )

    return lines
