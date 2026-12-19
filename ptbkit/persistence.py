"""Persistence for python-telegram-bot in Postgres, via asyncpg.

`PostgresPersistence` implements PTB's `BasePersistence`, so a bot's state (bot,
chat and user data, callback data and conversation states) survives restarts
without a pickle file in the checkout:

    from ptbkit.persistence import PostgresPersistence

    application = ApplicationBuilder().token(token).persistence(
        PostgresPersistence(pool_getter)).build()

`pool_getter` is any async callable returning an `asyncpg.Pool` (for example a
`DBPool.get_pool` classmethod); the table is created on first use and its name
can be changed with `table=`.

PTB only calls `flush()` when the application shuts down, and containers are
often killed on restart - so every update is written through to the database
immediately instead of waiting for the flush. Data is stored as pickled bytes,
exactly what `PicklePersistence` wrote to disk.
"""

from __future__ import annotations

import logging
import pickle
import re
from typing import TYPE_CHECKING, Any

from telegram.ext import BasePersistence, PersistenceInput

if TYPE_CHECKING:
    from asyncpg import Pool

logger = logging.getLogger(__name__)

BOT, CHAT, USER, CALLBACK, CONVERSATION = "bot", "chat", "user", "callback", "conversation"

_TABLE_RE = re.compile(r"^[a-z_][a-z0-9_]*$")
_CREATE = (
    "create table if not exists {table}"
    " (kind text not null, key bigint not null, data bytea not null,"
    " updated_at timestamptz not null default now(), primary key (kind, key))"
)


class PostgresPersistence(BasePersistence):
    """PTB persistence stored in one Postgres table.

    Args:
        pool_getter: Async callable returning the `asyncpg.Pool` to use.
        table: Table name (letters, digits and underscores only).
        update_interval: Seconds between PTB's persistence update runs.
    """

    def __init__(self, pool_getter, *, table: str = "ptb_persistence", update_interval: float = 60):
        super().__init__(store_data=PersistenceInput(), update_interval=update_interval)
        if not _TABLE_RE.match(table):
            raise ValueError(f"Invalid table name: {table!r}")
        self._pool_getter = pool_getter
        self._table = table
        self._pool = None
        self._ready = False
        self._bot_data: dict = {}
        self._chat_data: dict[int, dict] = {}
        self._user_data: dict[int, dict] = {}
        self._callback_data = None
        self._conversations: dict[str, dict] = {}
        self._conversations_loaded = False

    # -- database -------------------------------------------------------------

    async def _get_pool(self) -> "Pool":
        if self._pool is None:
            self._pool = await self._pool_getter()
        if not self._ready:
            async with self._pool.acquire() as connection:
                await connection.execute(_CREATE.format(table=self._table))
            self._ready = True
        return self._pool

    async def _load(self, kind: str, key: int = 0):
        pool = await self._get_pool()
        async with pool.acquire() as connection:
            return await connection.fetchval(
                f"select data from {self._table} where kind = $1 and key = $2", kind, key
            )

    async def _load_all(self, kind: str) -> dict[int, bytes]:
        pool = await self._get_pool()
        async with pool.acquire() as connection:
            rows = await connection.fetch(f"select key, data from {self._table} where kind = $1", kind)
        return {row["key"]: row["data"] for row in rows}

    async def _save(self, kind: str, key: int, data: Any) -> None:
        try:
            pool = await self._get_pool()
            async with pool.acquire() as connection:
                await connection.execute(
                    f"insert into {self._table}(kind, key, data, updated_at)"
                    " values ($1, $2, $3, now()) on conflict (kind, key) do update"
                    " set data = excluded.data, updated_at = now()",
                    kind, key, pickle.dumps(data),
                )
        except Exception:  # persistence must never break the bot
            logger.exception("Could not persist %s data for %s", kind, key)

    async def _delete(self, kind: str, key: int) -> None:
        pool = await self._get_pool()
        async with pool.acquire() as connection:
            await connection.execute(f"delete from {self._table} where kind = $1 and key = $2", kind, key)

    # -- reading at startup ---------------------------------------------------

    async def get_bot_data(self) -> dict:
        stored = await self._load(BOT)
        self._bot_data = pickle.loads(stored) if stored else {}
        return self._bot_data

    async def get_chat_data(self) -> dict[int, dict]:
        self._chat_data = {key: pickle.loads(data) for key, data in (await self._load_all(CHAT)).items()}
        return self._chat_data

    async def get_user_data(self) -> dict[int, dict]:
        self._user_data = {key: pickle.loads(data) for key, data in (await self._load_all(USER)).items()}
        return self._user_data

    async def get_callback_data(self):
        stored = await self._load(CALLBACK)
        self._callback_data = pickle.loads(stored) if stored else None
        return self._callback_data

    async def get_conversations(self, name: str) -> dict:
        if not self._conversations_loaded:
            stored = await self._load(CONVERSATION)
            self._conversations = pickle.loads(stored) if stored else {}
            self._conversations_loaded = True
        return self._conversations.get(name, {})

    # -- updates, written through to the database -----------------------------

    async def update_bot_data(self, data: dict) -> None:
        self._bot_data = data
        await self._save(BOT, 0, data)

    async def refresh_bot_data(self, bot_data: dict) -> None:
        pass  # single process: memory is the source of truth between flushes

    async def update_chat_data(self, chat_id: int, data: dict) -> None:
        self._chat_data[chat_id] = data
        await self._save(CHAT, chat_id, data)

    async def refresh_chat_data(self, chat_id: int, chat_data: dict) -> None:
        pass

    async def update_user_data(self, user_id: int, data: dict) -> None:
        self._user_data[user_id] = data
        await self._save(USER, user_id, data)

    async def refresh_user_data(self, user_id: int, user_data: dict) -> None:
        pass

    async def update_callback_data(self, data) -> None:
        self._callback_data = data
        await self._save(CALLBACK, 0, data)

    async def update_conversation(self, name: str, key, new_state) -> None:
        if new_state:
            self._conversations.setdefault(name, {})[key] = new_state
        else:
            self._conversations.get(name, {}).pop(key, None)
        await self._save(CONVERSATION, 0, self._conversations)

    async def drop_chat_data(self, chat_id: int) -> None:
        self._chat_data.pop(chat_id, None)
        await self._delete(CHAT, chat_id)

    async def drop_user_data(self, user_id: int) -> None:
        self._user_data.pop(user_id, None)
        await self._delete(USER, user_id)

    async def flush(self) -> None:
        """Write everything held in memory to the database."""
        if self.store_data.bot_data:
            await self._save(BOT, 0, self._bot_data)
        if self.store_data.callback_data:
            await self._save(CALLBACK, 0, self._callback_data)
        if self.store_data.chat_data:
            for chat_id, data in self._chat_data.items():
                await self._save(CHAT, chat_id, data)
        if self.store_data.user_data:
            for user_id, data in self._user_data.items():
                await self._save(USER, user_id, data)
