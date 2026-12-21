# Copyright 2026 Golam Sarowar Jahan Rifat
# SPDX-License-Identifier: Apache-2.0

from jml_mcp.core.entities.usage import TokenUsage


def test_usage_starts_at_zero() -> None:
    usage = TokenUsage()
    assert (usage.calls, usage.input_tokens, usage.output_tokens) == (0, 0, 0)


def test_adding_usage_sums_every_counter_and_leaves_the_originals_alone() -> None:
    first = TokenUsage(calls=1, input_tokens=100, output_tokens=40)
    second = TokenUsage(calls=2, input_tokens=50, output_tokens=10)
    total = first.plus(second)
    assert (total.calls, total.input_tokens, total.output_tokens) == (3, 150, 50)
    assert first.input_tokens == 100 and second.input_tokens == 50
