"""One place that turns provider errors into tool errors. The details never reach the caller."""

import math
from collections.abc import Iterator
from contextlib import contextmanager

from fastmcp.exceptions import ToolError

from jml_mcp.core.interfaces.directory import DirectoryError, DirectoryThrottled, InvalidUpn
from jml_mcp.core.interfaces.plans import PlanCorrupted, PlanNotFound, PlanStoreError
from jml_mcp.core.interfaces.retriever import InvalidSearch, RetrieverError
from jml_mcp.core.interfaces.tickets import TicketError, TicketNotFound


@contextmanager
def provider_errors() -> Iterator[None]:
    """A failed lookup always becomes an error. It must never read as "does not exist"."""
    try:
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
    except PlanNotFound:
        raise ToolError("plan not found") from None
    except PlanCorrupted:
        raise ToolError("the stored plan is damaged and cannot be used") from None
    except PlanStoreError:
        raise ToolError("the plan store could not be used") from None


@contextmanager
def search_errors() -> Iterator[None]:
    """A failed search is an error too. An empty answer means that no word matched."""
    try:
        yield
    except InvalidSearch as error:
        raise ToolError(str(error)) from None  # only says what is allowed
    except RetrieverError:
        raise ToolError("the runbooks could not be searched") from None
