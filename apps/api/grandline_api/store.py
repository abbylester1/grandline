"""Key-value storage for the API. Values are JSON.

Serverless functions keep nothing between requests, so every piece of state (users, crews, battles, the running
battle engine) lives here. `MemoryStore` is for tests and local dev; `RedisStore` is for Vercel (Upstash Redis from
the Vercel Marketplace sets REDIS_URL / KV_URL).
"""
from __future__ import annotations

import json
import os
import threading
import time
from typing import Any, Protocol


class Store(Protocol):
    def get(self, key: str) -> Any | None: ...
    def set(self, key: str, value: Any) -> None: ...
    def incr(self, key: str) -> int: ...
    def rpush(self, key: str, value: Any) -> None: ...
    def lrange(self, key: str) -> list: ...
    def acquire(self, key: str, ttl_seconds: int) -> bool: ...
    def release(self, key: str) -> None: ...


class MemoryStore:
    """In-process store. Values are round-tripped through JSON so tests catch anything Redis could not hold."""

    def __init__(self):
        self._kv: dict[str, str] = {}
        self._lists: dict[str, list[str]] = {}
        self._locks: dict[str, float] = {}
        self._mu = threading.Lock()

    def get(self, key):
        with self._mu:
            raw = self._kv.get(key)
        return None if raw is None else json.loads(raw)

    def set(self, key, value):
        raw = json.dumps(value)
        with self._mu:
            self._kv[key] = raw

    def incr(self, key):
        with self._mu:
            n = int(self._kv.get(key, "0")) + 1
            self._kv[key] = str(n)
            return n

    def rpush(self, key, value):
        raw = json.dumps(value)
        with self._mu:
            self._lists.setdefault(key, []).append(raw)

    def lrange(self, key):
        with self._mu:
            return [json.loads(x) for x in self._lists.get(key, [])]

    def acquire(self, key, ttl_seconds):
        now = time.monotonic()
        with self._mu:
            if self._locks.get(key, 0) > now:
                return False
            self._locks[key] = now + ttl_seconds
            return True

    def release(self, key):
        with self._mu:
            self._locks.pop(key, None)


class RedisStore:
    def __init__(self, client):
        self.r = client

    @classmethod
    def from_url(cls, url: str) -> "RedisStore":
        import redis  # only needed in deployment
        return cls(redis.Redis.from_url(url, decode_responses=True))

    def get(self, key):
        raw = self.r.get(key)
        return None if raw is None else json.loads(raw)

    def set(self, key, value):
        self.r.set(key, json.dumps(value))

    def incr(self, key):
        return int(self.r.incr(key))

    def rpush(self, key, value):
        self.r.rpush(key, json.dumps(value))

    def lrange(self, key):
        return [json.loads(x) for x in self.r.lrange(key, 0, -1)]

    def acquire(self, key, ttl_seconds):
        # The TTL frees the lock if a function times out while holding it.
        return bool(self.r.set(key, "1", nx=True, ex=ttl_seconds))

    def release(self, key):
        self.r.delete(key)


def store_from_env() -> Store:
    url = os.environ.get("REDIS_URL") or os.environ.get("KV_URL")
    if url:
        return RedisStore.from_url(url)
    if os.environ.get("VERCEL"):
        # On Vercel each request may run in a fresh instance, so an in-memory store would silently lose data.
        raise RuntimeError("REDIS_URL (or KV_URL) is required on Vercel. Add Upstash Redis from the Vercel Marketplace.")
    return MemoryStore()
