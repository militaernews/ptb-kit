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


# ---------------------------------------------------------------------------
# Telegram text limits
# ---------------------------------------------------------------------------
# Telegram counts text and media captions in UTF-16 code units after parsing
# the HTML, and rejects messages above 4096 characters (text) or 1024
# (caption). Long posts routinely exceed that, so the helpers below split
# HTML-formatted text into valid, self-contained chunks and truncate it when it
# has to stay a single message (edits).

_TELEGRAM_TAGS = frozenset({
    "b", "strong", "i", "em", "u", "ins", "s", "strike", "del", "code", "pre",
    "blockquote", "a", "tg-spoiler", "tg-emoji",
})

_TAG_RE = re.compile(r"<(/?)([a-zA-Z-]+)((?:\s[^>]*)?)>")
_ENTITY_RE = re.compile(r"&(?:#\d+|#x[0-9a-fA-F]+|\w+);")
_TOKEN_RE = re.compile(rf"<[^>]*>|{_ENTITY_RE.pattern}|.", re.DOTALL)


def _utf16_length(text: str) -> int:
    return len(text.encode("utf-16-le")) // 2


def _tag_info(raw: str):
    """(is_closing, name, is_self_closing) for a supported HTML tag, else None."""
    match = _TAG_RE.fullmatch(raw)
    if match is None:
        return None
    name = match.group(2).lower()
    if name not in _TELEGRAM_TAGS:
        return None
    return bool(match.group(1)), name, raw.endswith("/>")


def _tokenize(text: str):
    """(kind, raw, visible length) per token; kind is "tag" or "text"."""
    tokens = []
    for raw in _TOKEN_RE.findall(text):
        if raw.startswith("<") and _tag_info(raw) is not None:
            tokens.append(("tag", raw, 0))
        elif _ENTITY_RE.fullmatch(raw) is not None:
            tokens.append(("text", raw, _utf16_length(html.unescape(raw))))
        else:
            tokens.append(("text", raw, _utf16_length(raw)))
    return tokens


def _apply_tag(raw: str, stack: list) -> None:
    info = _tag_info(raw)
    if info is None:
        return
    is_closing, name, is_self_closing = info
    if is_closing:
        for index in range(len(stack) - 1, -1, -1):
            if stack[index][0] == name:
                del stack[index:]
                break
    elif not is_self_closing:
        stack.append((name, raw))


def _closing_tags(stack: list) -> str:
    return "".join(f"</{name}>" for name, _ in reversed(stack))


def visible_length(text: str) -> int:
    """Length as Telegram counts it: after parsing the HTML, in UTF-16 code units."""
    return sum(length for _, _, length in _tokenize(text))


def truncate_html(text: str, limit: int, ellipsis: str = "") -> str:
    """Cut *text* to at most *limit* visible characters, keeping valid HTML.

    Open tags at the cut point are closed so the result still parses.
    """
    if visible_length(text) <= limit:
        return text

    reserve = _utf16_length(ellipsis)
    out: list[str] = []
    stack: list = []
    visible = 0
    for kind, raw, length in _tokenize(text):
        if kind == "tag":
            _apply_tag(raw, stack)
            out.append(raw)
            continue
        if visible + length > limit - reserve:
            break
        out.append(raw)
        visible += length

    while out and not out[-1].startswith("<") and out[-1].isspace():
        out.pop()
    out.append(ellipsis)
    out.append(_closing_tags(stack))
    return "".join(out)


def split_html(text: str, limit: int) -> list[str]:
    """Split HTML-formatted *text* into chunks of at most *limit* visible characters.

    Every chunk is valid standalone HTML: tags open at a split point are closed
    at the end of one chunk and reopened (with their original attributes) at the
    start of the next. Splits prefer whitespace near the limit over cutting a
    word in half.
    """
    if limit <= 0:
        raise ValueError("limit must be positive")

    tokens = _tokenize(text)
    chunks: list[str] = []
    carried: list = []  # tags open at the start of the next chunk

    while tokens:
        chunk: list[str] = [raw for _, raw in carried]
        stack: list = list(carried)
        visible = 0
        # (chunk index, visible length, stack, source index) of the last whitespace.
        last_space = None
        index = 0

        while index < len(tokens):
            kind, raw, length = tokens[index]
            if kind == "tag":
                _apply_tag(raw, stack)
                chunk.append(raw)
                index += 1
                continue
            if visible and visible + length > limit:
                break
            if html.unescape(raw).isspace():
                last_space = (len(chunk), visible, list(stack), index)
            chunk.append(raw)
            visible += length
            index += 1

        if index >= len(tokens):
            chunks.append("".join(chunk) + _closing_tags(stack))
            break

        # Prefer the last whitespace before the overflow, unless that would leave
        # a nearly empty chunk. Otherwise cut exactly where the limit is reached.
        if last_space is not None and last_space[1] >= max(1, limit // 4):
            cut, _, stack_at_cut, source_index = last_space
            # The whitespace stays at the end of this chunk (invisible there), so
            # no separator is lost between the two messages.
            chunks.append("".join(chunk[:cut + 1]) + _closing_tags(stack_at_cut))
            tokens = tokens[source_index + 1:]
            carried = stack_at_cut
        else:
            while chunk and not chunk[-1].startswith("<") and chunk[-1].isspace():
                chunk.pop()
            chunks.append("".join(chunk) + _closing_tags(stack))
            tokens = tokens[index:]
            carried = stack

    return [chunk for chunk in chunks if chunk]
