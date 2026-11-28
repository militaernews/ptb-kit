"""Shared bot startup: environment settings and an application with logging and errors wired up."""

from __future__ import annotations

import logging
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from ptbkit.config import admin_ids, env_bool, env_int, env_str
from ptbkit.errors import ErrorReporter, chat_id
from ptbkit.logs import setup_logging


@dataclass(frozen=True)
class BotSettings:
    """The environment settings nearly every bot needs."""

    token: str
    admins: frozenset[int] = frozenset()
    log_chat_id: int | None = None
    log_thread_id: int | None = None
    res_path: str = "./res"
    container: bool = False

    @classmethod
    def from_env(
        cls,
        *,
        token_var: str = "TELEGRAM",
        admins_var: str = "ADMINS",
        required_token: bool = True,
    ) -> BotSettings:
        """Read settings from the environment; `ADMINS` accepts JSON or a comma list."""
        token = env_str(token_var)
        if required_token and not token:
            raise RuntimeError(f"{token_var} environment variable (bot token) is required")
        return cls(
            token=token,
            admins=admin_ids(env_str(admins_var)),
            log_chat_id=chat_id(env_int("LOG_GROUP_ID", 0)),
            log_thread_id=env_int("THREAD_ID", 0) or None,
            res_path=env_str("RES_PATH", "./res"),
            container=env_bool("CONTAINER", False),
        )


def setup_bot(
    settings: BotSettings,
    *,
    name: str = "bot",
    log_file: str | Path | None = None,
    log_level: int = logging.INFO,
    post_init: Callable[[Any], None] | None = None,
) -> Any:
    """Build a python-telegram-bot `Application` with safe logging and an error reporter.

    The admins and reporter are also stored in `bot_data` for handlers to read, so command
    menus and admin checks do not need their own globals.
    """
    setup_logging(level=log_level, file=log_file)
    from telegram.ext import ApplicationBuilder

    application = ApplicationBuilder().token(settings.token).build()
    reporter = ErrorReporter(name, chat_id=settings.log_chat_id, thread_id=settings.log_thread_id)
    application.add_error_handler(reporter.handler())
    application.bot_data["admins"] = settings.admins
    application.bot_data["error_reporter"] = reporter
    if post_init is not None:
        post_init(application)
    return application


def is_admin(application: Any, user_id: int) -> bool:
    """Whether a user is in the admins stored by `setup_bot`."""
    return user_id in application.bot_data.get("admins", frozenset())
