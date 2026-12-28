# Copyright 2026 Golam Sarowar Jahan Rifat
# SPDX-License-Identifier: Apache-2.0

"""LangGraph saves the text of an exception in the checkpoint file, so nodes raise codes only."""

from collections.abc import Awaitable, Callable
from enum import StrEnum
from functools import wraps
from typing import Any

from jml_mcp.core.interfaces.llm import LLMError
from jml_mcp.core.interfaces.request_server import ServerDown, ServerRefusal


class StopCode(StrEnum):
    MODEL_FAILED = "MODEL_FAILED"
    MODEL_ANSWER_INVALID = "MODEL_ANSWER_INVALID"
    SERVER_REFUSED = "SERVER_REFUSED"
    SERVER_DOWN = "SERVER_DOWN"
    TICKET_KEEPS_CHANGING = "TICKET_KEEPS_CHANGING"
    UNEXPECTED = "UNEXPECTED"


class AgentStop(Exception):
    """The run ended before it was done. Running the ticket again goes on where it stopped."""

    def __init__(self, code: StopCode, error_type: str = "") -> None:
        super().__init__(f"{code.value} {error_type}".strip())
        self.code = code


type Node[S] = Callable[[S], Awaitable[dict[str, Any]]]


def codes_only[S](node: Node[S]) -> Node[S]:
    """Let nothing but `AgentStop` out of a node. Of any other error only its class is kept."""

    @wraps(node)
    async def guarded(state: S) -> dict[str, Any]:
        try:
            return await node(state)
        except AgentStop:
            raise
        except ServerRefusal:
            raise AgentStop(StopCode.SERVER_REFUSED) from None
        except ServerDown:
            raise AgentStop(StopCode.SERVER_DOWN) from None
        except LLMError:
            raise AgentStop(StopCode.MODEL_FAILED) from None
        except Exception as error:
            raise AgentStop(StopCode.UNEXPECTED, type(error).__name__) from None

    return guarded
