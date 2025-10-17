# core/event_bus.py
import asyncio
from collections import defaultdict
from typing import Callable, Any, Coroutine, Dict, List


class EventBus:
    """Simple async EventBus with debug logging.
    Subscribers register async callbacks (coroutines) for named events.
    Publishing schedules all callbacks concurrently.
    """

    def __init__(self):
        self._subs: Dict[str, List[Callable[[Any], Coroutine]]] = defaultdict(list)
        self._lock = asyncio.Lock()

    async def subscribe(self, event_name: str, callback: Callable[[Any], Coroutine]) -> None:
        async with self._lock:
            if callback not in self._subs[event_name]:
                self._subs[event_name].append(callback)
            print(f"[EventBus] ✅ Subscribed: {callback.__qualname__} → '{event_name}' "
                  f"(total={len(self._subs[event_name])})")

    async def unsubscribe(self, event_name: str, callback: Callable[[Any], Coroutine]) -> None:
        async with self._lock:
            if callback in self._subs[event_name]:
                self._subs[event_name].remove(callback)
                print(f"[EventBus] 🔕 Unsubscribed: {callback.__qualname__} → '{event_name}'")

    async def publish(self, event_name: str, payload: Any = None) -> None:
        """Publish payload to all subscribers. Callbacks are scheduled concurrently."""
        async with self._lock:
            callbacks = list(self._subs.get(event_name, []))

        print(f"[EventBus] 📢 publish -> '{event_name}' ({len(callbacks)} subs) "
              f"payload_preview={str(payload)[:80]}")

        if not callbacks:
            return

        loop = asyncio.get_running_loop()
        for cb in callbacks:
            loop.create_task(self._safe_call(cb, payload))

    async def _safe_call(self, cb: Callable[[Any], Coroutine], payload: Any) -> None:
        try:
            await cb(payload)
        except Exception as e:
            print(f"[EventBus] ⚠️ Error in subscriber {cb}: {e}")


# ✅ Global shared singleton instance
event_bus = EventBus()
