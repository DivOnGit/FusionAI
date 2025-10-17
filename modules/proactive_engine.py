# File: modules/proactive_engine.py
"""
Async ProactiveEngine (v2)

- Fully async-native version for Fusion AI Phase 5.
- Works directly with AsyncMemoryManager (SQLite backend).
- No run_in_executor; all operations are non-blocking.
- Uses AsyncEventBus for real-time, concurrent event publishing.

Author: Divyam (Fusion AI)
"""

from __future__ import annotations
import asyncio
import time
from typing import Any, Callable, Coroutine, Dict

from core.predictive_triggers import PredictiveTriggers
from core.memory_manager_async import AsyncMemoryManager


# ---------------------------------------------------------------------
# 🔹 Async Event Bus
# ---------------------------------------------------------------------
class AsyncEventBus:
    """
    Simple asynchronous pub/sub system.
    Supports both sync and async callbacks.
    """
    def __init__(self):
        self._subs: Dict[str, list[Callable[[Any], Coroutine | None]]] = {}

    def subscribe(self, topic: str, callback: Callable[[Any], Coroutine | None]):
        """Register a callback to a topic."""
        self._subs.setdefault(topic, []).append(callback)

    async def publish(self, topic: str, payload: Any):
        """Publish payload to all subscribers concurrently."""
        callbacks = self._subs.get(topic, [])
        if not callbacks:
            return

        async def _run(cb):
            try:
                res = cb(payload)
                if asyncio.iscoroutine(res):
                    await res
            except Exception:
                # Prevent one subscriber from breaking others
                pass

        await asyncio.gather(*(_run(cb) for cb in callbacks))


# ---------------------------------------------------------------------
# 🔹 Proactive Engine (Async)
# ---------------------------------------------------------------------
class ProactiveEngineAsync:
    """
    Core module responsible for detecting behavioral patterns
    and publishing proactive suggestions.

    Uses:
    - PredictiveTriggers for habit detection
    - AsyncMemoryManager for persistence
    - AsyncEventBus for async event flow
    """

    def __init__(self, memory: AsyncMemoryManager, bus: AsyncEventBus | None = None):
        self.memory = memory
        self.triggers = PredictiveTriggers()
        self.bus = bus or AsyncEventBus()
        self._lock = asyncio.Lock()

    async def record_intent_observed(self, intent_name: str, meta: dict | None = None):
        """Logs an observed user intent and updates pattern memory."""
        async with self._lock:
            ts = time.time()
            self.triggers.record_intent(intent_name, ts)

            # Update persistent memory
            pm = await self.memory.get("pattern", intent_name, {"count": 0, "last": None})
            pm["count"] = pm.get("count", 0) + 1
            pm["last"] = ts
            await self.memory.set("pattern", intent_name, pm)

            # Check for proactive suggestion
            await self._maybe_emit_suggestion(intent_name)

    async def _user_opted_out(self) -> bool:
        val = await self.memory.get("prefs", "proactive_disabled", False)
        return bool(val)

    async def _maybe_emit_suggestion(self, intent_name: str):
        """Emit suggestion if the pattern frequency meets trigger criteria."""
        if await self._user_opted_out():
            return

        should, details = self.triggers.should_suggest(intent_name)
        if should:
            payload = {
                "intent": intent_name,
                "details": details,
                "timestamp": time.time(),
            }
            await self.bus.publish("intent.proactive_suggest", payload)

    async def set_proactive_enabled(self, enabled: bool):
        """Enable or disable proactive suggestions globally."""
        await self.memory.set("prefs", "proactive_disabled", not enabled)

    async def get_pattern_summary(self):
        """Return all stored patterns from memory."""
        return await self.memory.list_namespace("pattern")


# ---------------------------------------------------------------------
# 🔹 Demo Usage
# ---------------------------------------------------------------------
if __name__ == "__main__":
    import asyncio

    async def main():
        mem = AsyncMemoryManager()
        bus = AsyncEventBus()

        async def on_suggest(payload):
            print("💡 PROACTIVE SUGGESTION:", payload)

        bus.subscribe("intent.proactive_suggest", on_suggest)

        pe = ProactiveEngineAsync(mem, bus)
        # Simulate repeated user actions
        await pe.record_intent_observed("open_notion")
        await pe.record_intent_observed("open_notion")
        await pe.record_intent_observed("open_notion")

        await asyncio.sleep(0.3)
        print("📊 Pattern Summary:", await pe.get_pattern_summary())

    asyncio.run(main())
