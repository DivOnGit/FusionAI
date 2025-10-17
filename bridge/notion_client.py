# File: bridge/notion_client.py
"""
Async NotionClient using aiohttp.

- Minimal async interface: add_task / handle_action / flush_queue
- Uses aiohttp ClientSession for real HTTP calls when NOTION_TOKEN + NOTION_DATABASE_ID are present.
- For offline testing (no token), it queues items locally.
"""

from __future__ import annotations
import os
import time
import asyncio
from typing import Dict, Any, Optional
import aiohttp

NOTION_TOKEN_ENV = "NOTION_TOKEN"
NOTION_DATABASE_ID_ENV = "NOTION_DATABASE_ID"

class NotionClient:
    def __init__(self, token: Optional[str] = None, database_id: Optional[str] = None, session: Optional[aiohttp.ClientSession] = None):
        self.token = token or os.environ.get(NOTION_TOKEN_ENV)
        self.database_id = database_id or os.environ.get(NOTION_DATABASE_ID_ENV)
        self._queue: list[Dict[str, Any]] = []
        self._session = session
        self._own_session = False

    async def _ensure_session(self):
        if self._session is None:
            self._session = aiohttp.ClientSession()
            self._own_session = True

    async def add_task(self, title: str, when: str | None = None, properties: Dict[str, Any] | None = None) -> Dict[str, Any]:
        payload = {"title": title, "when": when, "properties": properties or {}, "created_at": time.time()}
        if not self.token or not self.database_id:
            payload["status"] = "queued"
            self._queue.append(payload)
            return payload

        # attempt real API request
        await self._ensure_session()
        url = f"https://api.notion.com/v1/pages"
        headers = {
            "Authorization": f"Bearer {self.token}",
            "Notion-Version": "2022-06-28",
            "Content-Type": "application/json",
        }
        # NOTE: Minimal payload—user should adapt to their database schema
        body = {
            "parent": {"database_id": self.database_id},
            "properties": {
                "Name": {"title": [{"text": {"content": title}}]},
            },
        }
        if when:
            body["properties"]["When"] = {"date": {"start": when}}
        async with self._session.post(url, json=body, headers=headers, timeout=10) as resp:
            if resp.status >= 200 and resp.status < 300:
                data = await resp.json()
                data["status"] = "sent"
                return data
            else:
                text = await resp.text()
                payload["status"] = "queued"
                payload["error"] = {"status": resp.status, "text": text}
                self._queue.append(payload)
                return payload

    async def handle_action(self, typ: str, payload: Dict[str, Any]) -> Dict[str, Any]:
        if typ == "notion.add_task":
            return await self.add_task(payload.get("title", "Untitled"), payload.get("when"), payload.get("properties"))
        raise ValueError(f"NotionClient cannot handle action type {typ}")

    async def flush_queue(self):
        """Try to send queued tasks if token+database_id present."""
        if not self.token or not self.database_id:
            return []
        await self._ensure_session()
        sent = []
        while self._queue:
            item = self._queue.pop(0)
            try:
                res = await self.add_task(item["title"], item.get("when"), item.get("properties"))
                sent.append(res)
            except Exception:
                # push back on failure
                item["status"] = "queued"
                self._queue.insert(0, item)
                break
        return sent

    async def close(self):
        if self._own_session and self._session:
            await self._session.close()

# Demo
if __name__ == "__main__":
    import asyncio
    async def main():
        nc = NotionClient()
        print(await nc.add_task("Test task async", "2025-10-20T19:00:00"))
        # Emulate having token in env (set before running for real)
        await nc.close()
    asyncio.run(main())
