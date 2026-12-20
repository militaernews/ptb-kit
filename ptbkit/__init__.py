"""Small pieces shared by the militaernews Telegram bots (python-telegram-bot).

- `Strings`: translations from `res/strings/<lang>.json`, picked by the user's Telegram language
- `setup_logging`: console (and optional file) logging that keeps the bot token out of the logs
- `ErrorReporter`: posts unhandled errors to a log group topic
- `admin_ids`, `env_bool`, `env_int`, `env_list`, `required_env`: environment settings
- `BotSettings`, `setup_bot`, `is_admin`: shared bot startup and admin checks
- `Stars`: Telegram Stars invoices, signed payloads and pre-checkout checks
- `Telemetry`: structured JSON events with an optional collector
- `mention`, `chunk`, `callback`, `inline_keyboard`: small Telegram UI helpers
- `split_html`, `truncate_html`, `visible_length`: Telegram-limit-aware HTML text handling
- `ptbkit.brand`: radar-style SVG logos from a small JSON description
- `ptbkit.flood`: flood-limit-safe Telegram calls (`FloodSafeBot`, needs python-telegram-bot)
- `ptbkit.persistence`: PTB `BasePersistence` in Postgres (needs asyncpg)
- `ptbkit.check`: tests that every translation is complete (`assert_complete`, `python -m ptbkit.check`)
"""

from ptbkit.bootstrap import BotSettings, is_admin, setup_bot
from ptbkit.config import admin_ids, env_bool, env_int, env_list, env_str, required_env
from ptbkit.errors import ErrorReporter, chat_id
from ptbkit.logs import setup_logging
from ptbkit.stars import CURRENCY, Stars, StarsData, StarsPayment, payment
from ptbkit.strings import Strings
from ptbkit.telemetry import Telemetry
from ptbkit.ui import (batched, callback, chunk, display_name, escape_html, inline_keyboard, mention,
                       parse_callback, split_html, truncate_html, visible_length)

__all__ = [
    "BotSettings",
    "CURRENCY",
    "ErrorReporter",
    "Stars",
    "StarsData",
    "StarsPayment",
    "Strings",
    "Telemetry",
    "admin_ids",
    "batched",
    "callback",
    "chat_id",
    "chunk",
    "display_name",
    "env_bool",
    "env_int",
    "env_list",
    "env_str",
    "escape_html",
    "inline_keyboard",
    "is_admin",
    "mention",
    "parse_callback",
    "payment",
    "required_env",
    "setup_bot",
    "setup_logging",
    "split_html",
    "truncate_html",
    "visible_length",
]
__version__ = "0.4.0"
