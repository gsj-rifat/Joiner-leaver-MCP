# Copyright 2026 Golam Sarowar Jahan Rifat
# SPDX-License-Identifier: Apache-2.0

"""One place that turns provider errors into tool errors. The details never reach the caller."""

import math
from collections.abc import Iterator
from contextlib import contextmanager

from fastmcp.exceptions import ToolError

from jml_mcp.core.interfaces.audit import AuditError
from jml_mcp.core.interfaces.directory import (
    DirectoryConflict,
    DirectoryError,
    DirectoryNotFound,
    DirectoryThrottled,
    InvalidUpn,
)
from jml_mcp.core.interfaces.plans import PlanCorrupted, PlanNotFound, PlanStoreError, StepNotFree
from jml_mcp.core.interfaces.retriever import InvalidSearch, RetrieverError
from jml_mcp.core.interfaces.tickets import TicketError, TicketNotFound


@contextmanager
def _record_errors() -> Iterator[None]:
    """The plan store and the audit log, which hold what the server itself recorded."""
    try:
        yield
    except PlanNotFound:
        raise ToolError("plan not found") from None
    except PlanCorrupted:
        raise ToolError("the stored plan is damaged and cannot be used") from None
    except StepNotFree:
        raise ToolError("the step is running or was just run, see get_audit") from None
    except PlanStoreError:
        raise ToolError("the plan store could not be used") from None
    except AuditError:
        raise ToolError("the audit log could not be used") from None


@contextmanager
def provider_errors() -> Iterator[None]:
    """A failed lookup always becomes an error. It must never read as "does not exist"."""
    try:
        with _record_errors():
            yield
    except TicketNotFound:
        raise ToolError("ticket not found") from None
    except TicketError:
        raise ToolError("the ticket system could not be reached") from None
    except InvalidUpn:
        raise ToolError("not a valid UPN of the configured domain") from None
    except DirectoryThrottled as error:
        seconds = math.ceil(error.retry_after_seconds)
        raise ToolError(f"the directory is busy, try again in {seconds} seconds") from None
    except DirectoryError:
        raise ToolError("the directory could not be reached") from None


@contextmanager
def change_errors() -> Iterator[None]:
    """What only a change can run into. Trying again does not help, so it must not read like an
    outage. A lookup does not use this: there, no failure may say that something is missing."""
    try:
        yield
    except DirectoryNotFound:
        raise ToolError("the directory has no such user, group or licence") from None
    except DirectoryConflict:
        raise ToolError("the directory refuses this change in its current state") from None


@contextmanager
def search_errors() -> Iterator[None]:
    """A failed search is an error too. An empty answer means that no word matched."""
    try:
        yield
    except InvalidSearch as error:
        raise ToolError(str(error)) from None  # only says what is allowed
    except RetrieverError:
        raise ToolError("the runbooks could not be searched") from None
