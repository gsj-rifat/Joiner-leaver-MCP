# Copyright 2026 Golam Sarowar Jahan Rifat
# SPDX-License-Identifier: Apache-2.0

from abc import ABC, abstractmethod
from enum import StrEnum

from jml_mcp.core.entities.approval import ApprovalCheck, PostedPlan
from jml_mcp.core.entities.draft import PlanAnswer
from jml_mcp.core.entities.execution import PlanHistory
from jml_mcp.core.entities.note import PostedNote
from jml_mcp.core.entities.reading import TicketReading
from jml_mcp.core.entities.request import RequestType
from jml_mcp.core.entities.ticket import Ticket


class RefusalCode(StrEnum):
    """The stable codes at the start of a tool error. Anything else is `REFUSED`."""

    PLAN_SUPERSEDED = "PLAN_SUPERSEDED"
    FORM_CHANGED = "FORM_CHANGED"
    TICKET_APPROVED = "TICKET_APPROVED"
    NOTHING_TO_ASK = "NOTHING_TO_ASK"
    FIELD_BLANK = "FIELD_BLANK"
    NOT_POSTED = "NOT_POSTED"
    REFUSED = "REFUSED"


class ServerRefusal(Exception):
    """The server answered with an error. Carries the code only, never the message."""

    def __init__(self, code: RefusalCode) -> None:
        super().__init__(code.value)
        self.code = code


class ServerDown(Exception):
    """No usable answer. The call may still have had its effect. Never carries a detail."""


class RequestServer(ABC):
    """The server as the agent sees it: its tools, and nothing else.

    Every method raises `ServerRefusal` or `ServerDown`. Repeating a call is always safe.
    """

    @abstractmethod
    async def get_request(self, issue_key: str) -> Ticket: ...

    @abstractmethod
    async def plan(self, kind: RequestType, issue_key: str) -> PlanAnswer: ...

    @abstractmethod
    async def post_plan(self, plan_id: str) -> PostedPlan: ...

    @abstractmethod
    async def post_questions(self, issue_key: str, reading: TicketReading) -> PostedNote: ...

    @abstractmethod
    async def check_approval(self, plan_id: str) -> ApprovalCheck: ...

    @abstractmethod
    async def get_audit(self, plan_id: str) -> PlanHistory: ...

    @abstractmethod
    async def execute_step(self, plan_id: str, step_id: str) -> None:
        """What the step did is read with `get_audit`, so the answer is not handed on."""

    @abstractmethod
    async def post_result(self, plan_id: str) -> PostedNote: ...
