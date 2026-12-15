"""Helpers for accessing the global execution time meter."""

from __future__ import annotations

import logging

from lamb.execution_time.meter import ExecutionTimeMeter
from lamb.utils import LambRequest, get_current_request

logger = logging.getLogger(__name__)


__all__ = ["get_global_etm"]


def get_global_etm(request: LambRequest | None = None) -> ExecutionTimeMeter:
    """Return the execution time meter attached to the current request.

    Args:
        request: Optional explicit request; falls back to the current request
            from context when not provided.

    Returns:
        The request's `ExecutionTimeMeter`, or a fresh standalone meter when no
            request is available. Note: a request without an attached meter
            (middleware not applied) yields None.

    Raises:
        Nothing new - contextvar lookup and attribute access on the request.
    """
    request = request or get_current_request()
    return request.lamb_execution_meter if request is not None else ExecutionTimeMeter()
