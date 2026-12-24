# Copyright 2026 Golam Sarowar Jahan Rifat
# SPDX-License-Identifier: Apache-2.0

import hashlib
import json

from jml_mcp.core.entities.ticket import TicketFields


def form_hash(fields: TicketFields) -> str:
    """SHA-256 of the whole request form, so any later change to it can be noticed.

    It is not anonymous: a name can be guessed and compared. It stays where the plan is kept.
    """
    content = fields.model_dump(mode="json")
    canonical = json.dumps(content, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()
