# File: bridge/automation_bridge.py
"""
Async AutomationBridge

- Uses asyncio.Queue for queued actions.
- Routes actions to async connectors: NotionClient (aiohttp), N8nHookClient (aiohttp), DeviceController (async).
- Publishes events on AsyncEventBus.
"""

from __future__ import annotations
import asyncio
from typing import Any, Dict, Optional

from bridge.n8n_hook import N8nHookClient
from bridge.notion_client import NotionClient
from bridge.device_controller import DeviceController
from modules.proactive_engine import AsyncEventBus  # reuse the AsyncEventBus

class AutomationBridgeAsync:
    def __init__(
            self,
            notion_client: Optional[NotionClient] = None,
            n8n_client: Optional[N8nHookClient] = None,
            device_controller: Optional[DeviceController] = None,
            event_bus: Optional[AsyncEventBus] = None,
    ):
        self.notion = notion_client or NotionClient()
        self.n8n = n8n_client or N8nHookClient()
        self.device = device_controller or DeviceController()
        self.bus = event_bus or AsyncEventBus()
        self._q: asyncio.Queue = asyncio.Queue()
        self._worker_task: asyncio.Task | None = None
        self._stopped = asyncio.Event()

    async def start(self):
        if self._worker_task and not self._worker_task.done():
            return
        self._stopped.clear()
        self._worker_task = asyncio.create_task(self._worker())

    async def stop(self):
        self._stopped.set()
        if self._worker_task:
            await self._worker_task

    async def enqueue_action(self, action: Dict[str, Any]):
        await self._q.put(action)
        await self.bus.publish("automation.action_enqueued", action)

    async def _worker(self):
        while not self._stopped.is_set():
            try:
                action = await asyncio.wait_for(self._q.get(), timeout=0.5)
            except asyncio.TimeoutError:
                continue
            try:
                result = await self._execute(action)
                await self.bus.publish("automation.action_done", {"action": action, "result": result})
            except Exception as e:
                await self.bus.publish("automation.action_failed", {"action": action, "error": str(e)})
            finally:
                self._q.task_done()

    async def _execute(self, action: Dict[str, Any]):
        typ = action.get("type", "")
        payload = action.get("payload", {})
        if typ.startswith("notion"):
            return await self.notion.handle_action(typ, payload)
        elif typ.startswith("n8n"):
            return await self.n8n.handle_action(typ, payload)
        elif typ.startswith("device"):
            return await self.device.handle_action(typ, payload)
        else:
            raise ValueError(f"Unknown action type: {typ}")


# Demo / smoke test
if __name__ == "__main__":
    import asyncio
    from core.memory_manager import MemoryManager
    from modules.proactive_engine import AsyncEventBus

    async def main():
        bus = AsyncEventBus()
        async def on_event(p):
            print("EVENT:", p)
        bus.subscribe("automation.action_done", on_event)
        bridge = AutomationBridgeAsync(event_bus=bus)
        await bridge.start()
        await bridge.enqueue_action({"type": "notion.add_task", "payload": {"title": "Practice DSA", "when": "2025-10-20T19:00:00"}})
        await bridge.enqueue_action({"type": "device.command", "payload": {"device_id": "living_room_light", "cmd": "toggle"}})
        await asyncio.sleep(1)
        await bridge.stop()

    asyncio.run(main())
