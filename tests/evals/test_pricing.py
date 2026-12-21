# Copyright 2026 Golam Sarowar Jahan Rifat
# SPDX-License-Identifier: Apache-2.0

import pytest

from evals.pricing import PRICES, estimate_cost
from jml_mcp.core.entities.usage import TokenUsage


def test_cost_is_tokens_times_price_per_million() -> None:
    usage = TokenUsage(calls=10, input_tokens=2_000_000, output_tokens=500_000)
    price = PRICES["gemini-3.5-flash-lite"]
    expected = 2 * price.input_per_million + 0.5 * price.output_per_million
    assert estimate_cost("gemini-3.5-flash-lite", usage) == pytest.approx(expected)


def test_a_scheduled_price_change_can_be_looked_up_separately() -> None:
    usage = TokenUsage(calls=1, input_tokens=1_000_000, output_tokens=1_000_000)
    now = estimate_cost("gemini-3.6-flash", usage)
    later = estimate_cost("gemini-3.6-flash", usage, from_2027=True)
    assert now is not None and later is not None and later > now


def test_models_without_a_scheduled_change_cost_the_same_in_2027() -> None:
    usage = TokenUsage(calls=1, input_tokens=1000, output_tokens=1000)
    assert estimate_cost("gemini-3.5-flash-lite", usage, from_2027=True) == estimate_cost(
        "gemini-3.5-flash-lite", usage
    )


def test_an_unknown_model_has_no_cost_instead_of_a_wrong_one() -> None:
    assert estimate_cost("gemini-unknown", TokenUsage(calls=1, input_tokens=5)) is None
