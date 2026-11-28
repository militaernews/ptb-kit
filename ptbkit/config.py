"""Settings helpers: parse environment variables and Telegram user ids."""

from __future__ import annotations

import json
import os
from collections.abc import Iterable

_TRUE = {"1", "true", "yes", "y", "on"}
_FALSE = {"0", "false", "no", "n", "off", ""}


def env_str(name: str, default: str = "") -> str:
    """An environment variable, with `default` when unset or empty."""
    return os.getenv(name) or default


def required_env(name: str) -> str:
    """An environment variable that must be set; raises RuntimeError with a clear message."""
    value = os.getenv(name, "").strip()
    if not value:
        raise RuntimeError(f"{name} environment variable is required")
    return value


def env_bool(name: str, default: bool = False) -> bool:
    """`"1"`, `"true"`, `"yes"`, `"on"` → True; `"0"`, `"false"`, `"no"`, `"off"`, empty → False."""
    value = os.getenv(name)
    if value is None:
        return default
    normalized = value.strip().lower()
    if normalized in _TRUE:
        return True
    if normalized in _FALSE:
        return False
    raise ValueError(f"{name} must be a boolean, got {value!r}")


def env_int(name: str, default: int = 0) -> int:
    """An integer environment variable; empty means `default`, invalid values raise ValueError."""
    raw = os.getenv(name, "").strip()
    return default if not raw else int(raw)


def env_list(name: str, default: Iterable[str] = ()) -> tuple[str, ...]:
    """A comma- or semicolon-separated environment variable, trimmed and without empty entries."""
    raw = os.getenv(name)
    if raw is None:
        return tuple(default)
    return tuple(part.strip() for part in raw.replace(";", ",").split(",") if part.strip())


def admin_ids(value: str | int | Iterable[int] | None) -> frozenset[int]:
    """Telegram user ids from a JSON list, a comma/semicolon list, or an iterable.

    `"1, 2;3"`, `"[1, 2]"` and `["1", "2"]` all become `frozenset({1, 2, 3})`.
    Empty or missing means no admins. Invalid entries raise ValueError.
    """
    if value is None or value == "":
        return frozenset()
    if isinstance(value, int):
        return frozenset({value})
    if isinstance(value, str):
        raw = value.strip()
        if raw.startswith("["):
            values = json.loads(raw)
            if not isinstance(values, list):
                raise ValueError("admin ids must be a list")
        else:
            values = [part.strip() for part in raw.replace(";", ",").split(",") if part.strip()]
        return frozenset(int(part) for part in values)
    return frozenset(int(part) for part in value)
