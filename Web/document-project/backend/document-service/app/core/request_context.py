"""
Request-scoped context helpers.
"""
from __future__ import annotations

from contextvars import ContextVar
from typing import Any


_request_context: ContextVar[dict[str, Any]] = ContextVar("document_request_context", default={})


def set_request_context(**context: Any) -> None:
    _request_context.set(context)


def get_request_context() -> dict[str, Any]:
    return dict(_request_context.get())


def clear_request_context() -> None:
    _request_context.set({})
