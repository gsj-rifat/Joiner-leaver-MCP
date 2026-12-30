# Copyright 2026 Golam Sarowar Jahan Rifat
# SPDX-License-Identifier: Apache-2.0

"""Gemini API prices in USD per 1 million tokens, for cost estimates only.

Source: Google AI Studio pricing page. The Flash and Flash-Lite rows were read on 2027-01-01, when
the price of both Flash models doubled. The Gemini 4 rows are from 2026-12-11. Output includes
thinking tokens. Check the page before relying on these numbers.
"""

from dataclasses import dataclass

from jml_mcp.core.entities.usage import TokenUsage


@dataclass(frozen=True)
class Price:
    input_per_million: float
    output_per_million: float


_FLASH = Price(1.50, 7.50)

PRICES: dict[str, Price] = {
    "gemini-3.6-flash": _FLASH,
    "gemini-3.8-flash": _FLASH,
    "gemini-3.5-flash-lite": Price(0.30, 2.50),
    "gemini-3.1-flash-lite": Price(0.25, 1.50),
    "gemini-4-hydrogen": Price(1.50, 7.50),
    "gemini-4-neon": Price(3.00, 15.00),
    "gemini-4-carbon": Price(4.00, 20.00),
}


def estimate_cost(model: str, usage: TokenUsage) -> float | None:
    """USD for the tokens used, or None if the model's price is not known."""
    price = PRICES.get(model)
    if price is None:
        return None
    spent = usage.input_tokens * price.input_per_million
    return (spent + usage.output_tokens * price.output_per_million) / 1_000_000
