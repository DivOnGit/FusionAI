# File: bridge/n8n_hook.py
"""
Async N8nHook client using aiohttp.

- trigger_workflow uses async POST to the webhook URL (if provided).
- handle_action routes "n8n.trigger"
"""

from __future__ import annotations
import os
import time
from typing import Dict, Any, Optional
import aiohttp

N8N_HOOK_ENV = "N8N_HOOK_URL"  # optional base url or pattern

class N8nHookClient:
    def __init__(self, base_hook_url: Optional[str] = None, session: Optional[aiohttp.ClientSession] = None):
        self.base_hook_url = base_hook_url or os.environ.get(N8N_HOOK_ENV)
        self._session = session
        self._own_session = False

    async def _ensure_session(self):
        if self._session is None:
            self._session = aiohttp.ClientSession()
            self._own_session = True

    async def trigger_workflow(self, workflow_id: str, payload: Dict[str, Any]) -> Dict[str, Any]:
        if not self.base_hook_url:
            # simulate queued action in offline mode
            return {"workflow_id": workflow_id, "payload": payload, "status": "queued", "ts": time.time()}
        await self._ensure_session()
        url = self.base_hook_url.rstrip("/") + f"/{workflow_id}"
        async with self._session.post(url, json=payload, timeout=10) as resp:
            if 200 <= resp.status < 300:
                data = await resp.json()
                return {"workflow_id": workflow_id, "payload": payload, "status": "triggered", "response": data, "ts": time.time()}
            else:
                text = await resp.text()
                return {"workflow_id": workflow_id, "payload": payload, "status": "failed", "error": {"code": resp.status, "text": text}, "ts": time.time()}

    async def handle_action(self, typ: str, payload: Dict[str, Any]) -> Dict[str, Any]:
        if typ == "n8n.trigger":
            workflow_id = payload.get("workflow_id", "default")
            return await self.trigger_workflow(workflow_id, payload.get("data", {}))
        raise ValueError(f"N8nHookClient cannot handle action type {typ}")

    async def close(self):
        if self._own_session and self._session:
            await self._session.close()

# Demo
if __name__ == "__main__":
    import asyncio
    async def main():
        c = N8nHookClient()
        print(await c.trigger_workflow("daily-DSA", {"task": "review"}))
        await c.close()
    asyncio.run(main())
