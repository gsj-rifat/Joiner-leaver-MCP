# Copyright 2026 Golam Sarowar Jahan Rifat
# SPDX-License-Identifier: Apache-2.0

from types import MappingProxyType

from jml_mcp.core.entities.plan import StepKind
from jml_mcp.core.entities.request import RequestType

# These kinds carry a group name in params["group"].
GROUP_KINDS = frozenset({StepKind.ADD_GROUP, StepKind.REMOVE_GROUP})

# The one param each kind takes. A kind that is not listed takes none.
PARAM_KEY = {
    StepKind.CREATE_USER: "display_name",
    StepKind.ADD_GROUP: "group",
    StepKind.REMOVE_GROUP: "group",
    StepKind.ASSIGN_LICENSE: "sku",
    StepKind.REMOVE_LICENSE: "sku",
    StepKind.SET_USAGE_LOCATION: "location",
    StepKind.CREATE_SUBTASK: "topic",
}

# These kinds give a person something, so what is given must be in the row of their role.
# Removals are not listed: taking access away is the safe direction.
ROLE_SCOPED_KINDS = frozenset({StepKind.ADD_GROUP, StepKind.ASSIGN_LICENSE})

# Every other kind targets a user (a UPN). A sub-task targets the parent issue key instead.
ISSUE_TARGET_KINDS = frozenset({StepKind.CREATE_SUBTASK})

# The kinds each plan type may hold. A joiner plan never disables or removes, a leaver plan never
# creates or grants. Only a sub-task fits both.
KINDS_BY_TYPE = MappingProxyType(
    {
        RequestType.JOINER: frozenset(
            {
                StepKind.CREATE_USER,
                StepKind.SET_USAGE_LOCATION,
                StepKind.ADD_GROUP,
                StepKind.ASSIGN_LICENSE,
                StepKind.CREATE_SUBTASK,
            }
        ),
        RequestType.LEAVER: frozenset(
            {
                StepKind.DISABLE_USER,
                StepKind.REVOKE_SESSIONS,
                StepKind.REMOVE_GROUP,
                StepKind.REMOVE_LICENSE,
                StepKind.CREATE_SUBTASK,
            }
        ),
    }
)

# These kinds take access away. None of them can be rolled back.
ACCESS_REMOVING_KINDS = frozenset(
    {
        StepKind.DISABLE_USER,
        StepKind.REVOKE_SESSIONS,
        StepKind.REMOVE_GROUP,
        StepKind.REMOVE_LICENSE,
    }
)

# Reversibility comes from here, not from the planner. A rollback may only take access away, so
# a step that is not listed is irreversible: rolling back an offboarding can never turn the
# account back on. The usage location and a sub-task give no access and are not rolled back.
ROLLBACK_KIND = MappingProxyType(
    {
        StepKind.CREATE_USER: StepKind.DISABLE_USER,
        StepKind.ADD_GROUP: StepKind.REMOVE_GROUP,
        StepKind.ASSIGN_LICENSE: StepKind.REMOVE_LICENSE,
    }
)
