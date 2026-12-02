from jml_mcp.core.entities.plan import StepKind

# These kinds carry a group name in params["group"].
GROUP_KINDS = frozenset({StepKind.ADD_GROUP, StepKind.REMOVE_GROUP})

# The one param each kind takes. A kind that is not listed takes none.
PARAM_KEY = {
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
