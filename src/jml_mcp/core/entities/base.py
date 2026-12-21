# Copyright 2026 Golam Sarowar Jahan Rifat
# SPDX-License-Identifier: Apache-2.0

from pydantic import BaseModel, ConfigDict


class FrozenModel(BaseModel):
    """Base for all data contracts: immutable, and unknown fields are rejected."""

    model_config = ConfigDict(frozen=True, extra="forbid")
