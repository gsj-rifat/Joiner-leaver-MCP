"""Shared constants and type aliases for tests. The fixtures that use them live in conftest.py."""

from collections.abc import Callable
from datetime import UTC, datetime

from jml_mcp.core.entities.plan import Plan, Step

USER = "max.muster@test.example.com"
DOMAIN = "test.example.com"
CREATED_AT = datetime(2026, 12, 10, 9, 0, tzinfo=UTC)
APPROVED_AT = datetime(2026, 12, 10, 10, 0, tzinfo=UTC)

StepFactory = Callable[..., Step]
PlanFactory = Callable[..., Plan]
