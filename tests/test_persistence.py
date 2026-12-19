"""Postgres persistence for PTB, against a fake asyncpg pool."""

import asyncio
from contextlib import asynccontextmanager

import pytest

pytest.importorskip("telegram")

from ptbkit.persistence import BOT, CHAT, USER, PostgresPersistence  # noqa: E402


class FakeConnection:
    def __init__(self, store):
        self.store = store

    async def execute(self, sql, *args):
        if not args:  # create table
            return
        if len(args) == 2:  # delete
            kind, key = args
            self.store.pop((kind, key), None)
            return
        kind, key, data = args
        self.store[(kind, key)] = data

    async def fetchval(self, sql, kind, key=0):
        return self.store.get((kind, key))

    async def fetch(self, sql, kind):
        return [{"key": key, "data": data}
                for (kind_, key), data in self.store.items() if kind_ == kind]


class FakePool:
    def __init__(self):
        self.store = {}

    @asynccontextmanager
    async def acquire(self):
        yield FakeConnection(self.store)


def _getter(pool):
    async def get_pool():
        return pool
    return get_pool


def test_state_round_trips_through_the_database():
    async def scenario():
        pool = FakePool()
        first = PostgresPersistence(_getter(pool))
        assert await first.get_bot_data() == {}
        assert await first.get_chat_data() == {}

        bingo = [["x", True], ["y", False]]
        await first.update_bot_data({"bingo": bingo})
        await first.update_chat_data(-100, {"media_group": 7})
        await first.update_user_data(42, {"captcha": "abc"})
        await first.update_callback_data({"data": (("a",),), "conversations": {}})
        await first.update_conversation("conv", (1, "2"), 3)
        # Written through immediately, not only on PTB's shutdown flush.
        assert (BOT, 0) in pool.store and (CHAT, -100) in pool.store

        second = PostgresPersistence(_getter(pool))
        assert await second.get_bot_data() == {"bingo": bingo}
        assert await second.get_chat_data() == {-100: {"media_group": 7}}
        assert await second.get_user_data() == {42: {"captcha": "abc"}}
        assert await second.get_callback_data() == {"data": (("a",),), "conversations": {}}
        assert await second.get_conversations("conv") == {(1, "2"): 3}

    asyncio.run(scenario())


def test_dropping_data_deletes_it():
    async def scenario():
        pool = FakePool()
        persistence = PostgresPersistence(_getter(pool))
        await persistence.update_chat_data(-100, {"x": 1})
        await persistence.update_user_data(42, {"y": 2})
        assert (CHAT, -100) in pool.store and (USER, 42) in pool.store

        await persistence.drop_chat_data(-100)
        await persistence.drop_user_data(42)
        assert pool.store == {}
        assert await persistence.get_chat_data() == {}

    asyncio.run(scenario())


def test_table_name_is_validated():
    with pytest.raises(ValueError):
        PostgresPersistence(_getter(FakePool()), table="ptb; drop table users")
