# Copyright 2026 Golam Sarowar Jahan Rifat
# SPDX-License-Identifier: Apache-2.0

"""What the agent remembers between two runs. Ids, codes and times only: this is saved to a file."""

from typing import Literal, TypedDict

type WaitFor = Literal["approval", "time", "person"]
type NextMove = Literal["run", "wait", "finish", "replan"]


class Waiting(TypedDict):
    reason: WaitFor
    until: str | None  # the server's time as ISO text, only if the reason is "time"


class AgentState(TypedDict, total=False):
    """It says where to go on, never what is allowed. Approval and progress are read again."""

    issue_key: str
    request_type: str | None
    plan_id: str | None
    contradicts: list[str]  # names of form fields
    other_topic: bool
    replans: int  # within one run
    refused: str | None  # why the plan could not be shown again
    tried: list[str]  # steps this run has tried
    move: NextMove
    step_id: str | None
    report: bool
    waiting: Waiting | None
    outcome: str | None
