"""Disable automatic retries for operations without safe replay."""

from __future__ import annotations

from functools import wraps
from typing import Callable, Optional, ParamSpec, TypeVar, cast

from ._generated.core.request_options import RequestOptions

_P = ParamSpec("_P")
_R = TypeVar("_R")


def once(method: Callable[_P, _R]) -> Callable[_P, _R]:
    """Fern's request_options is keyword-only. Preserve its other settings."""
    @wraps(method)
    def call(*args: _P.args, **kwargs: _P.kwargs) -> _R:
        options = cast(Optional[RequestOptions], kwargs.get("request_options"))
        kwargs["request_options"] = {**(options or {}), "max_retries": 0}
        return method(*args, **kwargs)

    return call
