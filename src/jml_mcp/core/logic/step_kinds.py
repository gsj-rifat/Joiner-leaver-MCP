from jml_mcp.core.entities.plan import StepKind

# These kinds carry a group name in params["group"].
GROUP_KINDS = frozenset({StepKind.ADD_GROUP, StepKind.REMOVE_GROUP})

# Every other kind targets a user (a UPN). A sub-task targets the parent issue key instead.
ISSUE_TARGET_KINDS = frozenset({StepKind.CREATE_SUBTASK})
