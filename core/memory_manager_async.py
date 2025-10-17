# File: core/memory_manager_async.py
"""
Async MemoryManager (SQLite-based)

- Uses aiosqlite for fully non-blocking persistence
- Supports namespaces, TTL (time-to-live), and basic CRUD operations
- Replaces JSON-based MemoryManager from Phase 4
- Designed for Phase 5 async architecture

Author: Divyam (Fusion AI)
"""

from __future__ import annotations
import json
import time
import aiosqlite
from typing import Any, Dict, Optional

DEFAULT_DB_PATH = "data/memory_store.db"


class AsyncMemoryManager:
    def __init__(self, db_path: str = DEFAULT_DB_PATH):
        self.db_path = db_path
        self._initialized = False

    async def _init_db(self):
        if self._initialized:
            return
        async with aiosqlite.connect(self.db_path) as db:
            await db.execute("""
                             CREATE TABLE IF NOT EXISTS memory_store (
                             namespace TEXT,
                             key TEXT,
                             value TEXT,
                             expires_at REAL,
                             PRIMARY KEY (namespace, key)
                                 )
                             """)
            await db.commit()
        self._initialized = True

    async def set(self, namespace: str, key: str, value: Any, ttl_seconds: Optional[int] = None):
        await self._init_db()
        expires_at = time.time() + ttl_seconds if ttl_seconds else None
        async with aiosqlite.connect(self.db_path) as db:
            await db.execute(
                "REPLACE INTO memory_store (namespace, key, value, expires_at) VALUES (?, ?, ?, ?)",
                (namespace, key, json.dumps(value), expires_at),
            )
            await db.commit()

    async def get(self, namespace: str, key: str, default: Any = None) -> Any:
        await self._init_db()
        async with aiosqlite.connect(self.db_path) as db:
            async with db.execute(
                    "SELECT value, expires_at FROM memory_store WHERE namespace=? AND key=?", (namespace, key)
            ) as cursor:
                row = await cursor.fetchone()
                if not row:
                    return default
                value_json, expires_at = row
                if expires_at is not None and time.time() >= expires_at:
                    await db.execute(
                        "DELETE FROM memory_store WHERE namespace=? AND key=?", (namespace, key)
                    )
                    await db.commit()
                    return default
                return json.loads(value_json)

    async def delete(self, namespace: str, key: str) -> bool:
        await self._init_db()
        async with aiosqlite.connect(self.db_path) as db:
            await db.execute("DELETE FROM memory_store WHERE namespace=? AND key=?", (namespace, key))
            await db.commit()
        return True

    async def list_namespace(self, namespace: str) -> Dict[str, Any]:
        await self._init_db()
        async with aiosqlite.connect(self.db_path) as db:
            now = time.time()
            async with db.execute(
                    "SELECT key, value, expires_at FROM memory_store WHERE namespace=?", (namespace,)
            ) as cursor:
                items = {}
                async for key, value_json, expires_at in cursor:
                    if expires_at is not None and now >= expires_at:
                        await db.execute(
                            "DELETE FROM memory_store WHERE namespace=? AND key=?", (namespace, key)
                        )
                        continue
                    items[key] = json.loads(value_json)
                await db.commit()
                return items

    async def clear_namespace(self, namespace: str):
        await self._init_db()
        async with aiosqlite.connect(self.db_path) as db:
            await db.execute("DELETE FROM memory_store WHERE namespace=?", (namespace,))
            await db.commit()

    async def cleanup_expired(self):
        """Remove all expired entries across namespaces."""
        await self._init_db()
        now = time.time()
        async with aiosqlite.connect(self.db_path) as db:
            await db.execute("DELETE FROM memory_store WHERE expires_at IS NOT NULL AND expires_at <= ?", (now,))
            await db.commit()

    async def dump(self) -> Dict[str, Dict[str, Any]]:
        """Return a full dump of the memory (for debugging)."""
        await self._init_db()
        async with aiosqlite.connect(self.db_path) as db:
            data: Dict[str, Dict[str, Any]] = {}
            async with db.execute("SELECT namespace, key, value FROM memory_store") as cursor:
                async for ns, key, value_json in cursor:
                    data.setdefault(ns, {})[key] = json.loads(value_json)
            return data


# 🚀 DEMO (run directly)
if __name__ == "__main__":
    import asyncio

    async def main():
        mem = AsyncMemoryManager()
        await mem.set("prefs", "theme", "dark")
        await mem.set("session", "temp_key", "12345", ttl_seconds=2)
        print("Theme:", await mem.get("prefs", "theme"))
        await asyncio.sleep(3)
        print("Temp key (expired):", await mem.get("session", "temp_key", "expired"))
        await mem.set("facts", "username", {"name": "Divyam", "role": "AI Engineer"})
        print("Facts:", await mem.list_namespace("facts"))
        print("Dump:", await mem.dump())

    asyncio.run(main())
