"""Small Telegram UI helpers: mentions, message chunking and callback data.

Pure helpers take any object with the expected attributes and return strings, so they are easy to
test. Only `inline_keyboard` imports python-telegram-bot, and only when it is called.
"""

from __future__ import annotations

import html
import re
from collections.abc import Iterable, Sequence
from typing import Any

MAX_MESSAGE = 4096
MAX_CALLBACK_BYTES = 64

_MDV2_SPECIAL = re.compile(r"([_*\[\]()~`>#+\-=|{}.!\\])")


def escape_html(text: object) -> str:
    """Escape a string for Telegram's HTML parse mode."""
    return html.escape(str(text), quote=False)


def display_name(user: Any) -> str:
    """A user's best available name, without a mention link."""
    username = getattr(user, "username", None)
    if username:
        return f"@{username}"
    first = getattr(user, "first_name", "") or ""
    last = getattr(user, "last_name", "") or ""
    return " ".join(part for part in (first, last) if part) or str(getattr(user, "id", ""))


def mention(user: Any, parse_mode: str = "HTML") -> str:
    """A tappable mention that shows the user's name but leaks no message content."""
    uid = getattr(user, "id", None)
    name = display_name(user)
    if uid is None:
        return escape_html(name)
    if parse_mode.upper() == "HTML":
        return f'<a href="tg://user?id={int(uid)}">{escape_html(name)}</a>'
    if parse_mode.upper() == "MARKDOWNV2":
        escaped = _MDV2_SPECIAL.sub(lambda match: "\\" + match.group(1), name)
        return f"[{escaped}](tg://user?id={int(uid)})"
    raise ValueError(f"unsupported parse mode: {parse_mode}")


def chunk(text: str, limit: int = MAX_MESSAGE) -> list[str]:
    """Split text into chunks of at most `limit` characters, preferring line boundaries."""
    if limit < 1:
        raise ValueError("limit must be positive")
    lines: list[str] = []
    for line in text.split("\n"):
        while len(line) > limit:
            lines.append(line[:limit])
            line = line[limit:]
        lines.append(line)
    chunks: list[str] = []
    current = ""
    for line in lines:
        candidate = line if not current else f"{current}\n{line}"
        if len(candidate) <= limit:
            current = candidate
        else:
            if current:
                chunks.append(current)
            current = line
    if current or not chunks:
        chunks.append(current)
    return chunks


def callback(prefix: str, *parts: object) -> str:
    """Build colon-separated callback data, refusing anything over Telegram's 64-byte limit."""
    data = ":".join((prefix,) + tuple(str(part) for part in parts))
    if ":" in prefix or len(data.encode("utf-8")) > MAX_CALLBACK_BYTES:
        raise ValueError("callback data is too long (max 64 bytes)")
    return data


def parse_callback(data: str | None, prefix: str) -> tuple[str, ...] | None:
    """The parts after `prefix`, or None when the data belongs to another handler."""
    if not data:
        return None
    parts = data.split(":")
    return tuple(parts[1:]) if parts[0] == prefix else None


def inline_keyboard(
    rows: Sequence[Sequence[tuple[str, str] | dict[str, str]]],
) -> Any:
    """Build an `InlineKeyboardMarkup`. Buttons are `(text, callback_data)` or dicts with `url`."""
    from telegram import InlineKeyboardButton, InlineKeyboardMarkup

    keyboard = []
    for row in rows:
        buttons = []
        for button in row:
            if isinstance(button, dict):
                spec = button
            elif len(button) == 2 and isinstance(button[1], dict):
                spec = {"text": button[0], **button[1]}
            else:
                spec = {"text": button[0], "callback_data": button[1]}
            buttons.append(
                InlineKeyboardButton(spec["text"], url=spec.get("url"), callback_data=spec.get("callback_data"))
            )
        keyboard.append(buttons)
    return InlineKeyboardMarkup(keyboard)


def dedent(text: str) -> str:
    """Remove a common leading indent from a multi-line template string."""
    lines = text.splitlines()
    indents = [len(line) - len(line.lstrip()) for line in lines if line.strip()]
    if not indents:
        return text.strip()
    margin = min(indents)
    return "\n".join(line[margin:] if line.strip() else "" for line in lines).strip()


def batched(items: Iterable[Any], size: int) -> list[list[Any]]:
    """Split an iterable into lists of at most `size` — handy for keyboard rows and leaderboards."""
    if size < 1:
        raise ValueError("size must be positive")
    rows: list[list[Any]] = []
    row: list[Any] = []
    for item in items:
        row.append(item)
        if len(row) == size:
            rows.append(row)
            row = []
    if row:
        rows.append(row)
    return rows
