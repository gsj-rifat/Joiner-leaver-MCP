# Copyright 2026 Golam Sarowar Jahan Rifat
# SPDX-License-Identifier: Apache-2.0

"""Gemini API prices in USD per 1 million tokens, for cost estimates only.

Source: Google AI Studio pricing page, read on 2026-12-11. The 3.6 and 3.8 Flash and the Gemini 4
rows were read word for word. The Flash-Lite rows come from a summary of the page and are less
certain. Output includes thinking tokens. Check the page before relying on these numbers.
"""

from dataclasses import dataclass

from jml_mcp.core.entities.usage import TokenUsage


@dataclass(frozen=True)
class Price:
    input_per_million: float
    output_per_million: float
    # (input, output) from 1 January 2027, if Google announced a change
    from_2027: tuple[float, float] | None = None


_FLASH = Price(0.75, 3.75, from_2027=(1.50, 7.50))

PRICES: dict[str, Price] = {
    "gemini-3.6-flash": _FLASH,
    "gemini-3.8-flash": _FLASH,
    "gemini-3.5-flash-lite": Price(0.30, 2.50),
    "gemini-3.1-flash-lite": Price(0.25, 1.50),
    "gemini-4-hydrogen": Price(1.50, 7.50),
    "gemini-4-neon": Price(3.00, 15.00),
    "gemini-4-carbon": Price(4.00, 20.00),
}


def estimate_cost(model: str, usage: TokenUsage, from_2027: bool = False) -> float | None:
    """USD for the tokens used, or None if the model's price is not known."""
    price = PRICES.get(model)
    if price is None:
        return None
    rate_in, rate_out = (
        price.from_2027
        if from_2027 and price.from_2027
        else (price.input_per_million, price.output_per_million)
    )
    return (usage.input_tokens * rate_in + usage.output_tokens * rate_out) / 1_000_000
