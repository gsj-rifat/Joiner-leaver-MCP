# Copyright 2026 Golam Sarowar Jahan Rifat
# SPDX-License-Identifier: Apache-2.0

"""The kind tables that plan types and reversibility come from (ADR-006, second amendment)."""

import pytest

from jml_mcp.core.entities.plan import StepKind
from jml_mcp.core.entities.request import RequestType
from jml_mcp.core.logic.step_kinds import (
    ACCESS_REMOVING_KINDS,
    KINDS_BY_TYPE,
    ROLE_SCOPED_KINDS,
    ROLLBACK_KIND,
)

K = StepKind


def test_each_plan_type_has_exactly_its_kinds() -> None:
    assert KINDS_BY_TYPE == {
        RequestType.JOINER: {
            K.CREATE_USER,
            K.SET_USAGE_LOCATION,
            K.ADD_GROUP,
            K.ASSIGN_LICENSE,
            K.CREATE_SUBTASK,
        },
        RequestType.LEAVER: {
            K.DISABLE_USER,
            K.REVOKE_SESSIONS,
            K.REMOVE_GROUP,
            K.REMOVE_LICENSE,
            K.CREATE_SUBTASK,
        },
    }


def test_every_kind_fits_some_plan_type_and_only_a_subtask_fits_both() -> None:
    joiner, leaver = KINDS_BY_TYPE[RequestType.JOINER], KINDS_BY_TYPE[RequestType.LEAVER]
    assert joiner | leaver == set(StepKind)
    assert joiner & leaver == {K.CREATE_SUBTASK}


def test_the_rollback_table_is_exactly_this() -> None:
    assert dict(ROLLBACK_KIND) == {
        K.CREATE_USER: K.DISABLE_USER,
        K.ADD_GROUP: K.REMOVE_GROUP,
        K.ASSIGN_LICENSE: K.REMOVE_LICENSE,
    }


def test_a_rollback_only_takes_access_away() -> None:
    assert set(ROLLBACK_KIND.values()) <= ACCESS_REMOVING_KINDS


def test_taking_access_away_can_never_be_rolled_back() -> None:
    """So rolling back an offboarding can never turn an account back on."""
    assert not set(ROLLBACK_KIND) & ACCESS_REMOVING_KINDS
    assert K.DISABLE_USER not in ROLLBACK_KIND


def test_every_kind_that_gives_access_can_be_rolled_back() -> None:
    assert ROLE_SCOPED_KINDS | {K.CREATE_USER} <= set(ROLLBACK_KIND)


def test_the_access_removing_kinds_are_the_leaver_directory_kinds() -> None:
    assert ACCESS_REMOVING_KINDS == KINDS_BY_TYPE[RequestType.LEAVER] - {K.CREATE_SUBTASK}


def test_the_tables_cannot_be_changed_at_runtime() -> None:
    with pytest.raises(TypeError):
        ROLLBACK_KIND[K.SET_USAGE_LOCATION] = K.DISABLE_USER  # type: ignore[index]
    with pytest.raises(TypeError):
        KINDS_BY_TYPE[RequestType.JOINER] = frozenset(StepKind)  # type: ignore[index]
