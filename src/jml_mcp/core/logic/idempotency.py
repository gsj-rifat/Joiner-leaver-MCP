# Copyright 2026 Golam Sarowar Jahan Rifat
# SPDX-License-Identifier: Apache-2.0


def idempotency_key(approved_plan_hash: str, step_id: str) -> str:
    """One key per step of one approved plan, so a retry can never create a duplicate."""
    return f"{approved_plan_hash}:{step_id}"
