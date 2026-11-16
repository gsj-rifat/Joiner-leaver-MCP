from pydantic import BaseModel, ConfigDict


class FrozenModel(BaseModel):
    """Base for all data contracts: immutable, and unknown fields are rejected."""

    model_config = ConfigDict(frozen=True, extra="forbid")
