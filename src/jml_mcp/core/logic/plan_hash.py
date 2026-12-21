# Copyright 2026 Golam Sarowar Jahan Rifat
# SPDX-License-Identifier: Apache-2.0

import hashlib
import json

from jml_mcp.core.entities.plan import Plan


def plan_hash(plan: Plan) -> str:
    """SHA-256 of the canonical JSON of the approved plan content (see ADR-006).

    Not approved content, so not hashed: plan id and creation time (metadata) and step status
    (it changes during execution).
    """
    content = plan.model_dump(mode="json", exclude={"plan_id", "created_at"})
    for step in content["steps"]:
        del step["status"]
    canonical = json.dumps(content, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()
