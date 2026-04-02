"""
In-memory statistics cache helpers.
"""
from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any, Optional


_cache: dict[str, tuple[Any, datetime]] = {}
_CACHE_TTL = 300  # 5分钟


def get_statistics_cache(key: str) -> Optional[Any]:
    value = _cache.get(key)
    if value is None:
        return None

    payload, expiry = value
    if datetime.now() >= expiry:
        _cache.pop(key, None)
        return None
    return payload


def set_statistics_cache(key: str, value: Any) -> None:
    _cache[key] = (value, datetime.now() + timedelta(seconds=_CACHE_TTL))


def invalidate_statistics_cache(prefix: str | None = None) -> None:
    if prefix is None:
        _cache.clear()
        return

    keys = [key for key in list(_cache.keys()) if key.startswith(prefix)]
    for key in keys:
        _cache.pop(key, None)
