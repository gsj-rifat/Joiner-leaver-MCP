def idempotency_key(approved_plan_hash: str, step_id: str) -> str:
    """One key per step of one approved plan, so a retry can never create a duplicate."""
    return f"{approved_plan_hash}:{step_id}"
