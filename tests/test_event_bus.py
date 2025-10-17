# tests/test_event_bus.py
"""
Simple unit tests for EventBus. No external testing frameworks required.
Run with: python -m tests.test_event_bus
(Or integrate with pytest later.)
"""
import asyncio
from core.event_bus import EventBus

async def _run_test():
    bus = EventBus()
    results = []

    async def ah(payload):
        results.append(('a', payload))

    def sh(payload):
        results.append(('s', payload))

    await bus.subscribe('evt', ah)
    await bus.subscribe('evt', sh)

    await bus.publish('evt', {'x': 1})
    # allow microtasks to complete
    await asyncio.sleep(0.05)

    assert any(r[0] == 'a' for r in results), "async handler not called"
    assert any(r[0] == 's' for r in results), "sync handler not called"
    print("EventBus basic subscribe/publish test passed")

if __name__ == "__main__":
    asyncio.run(_run_test())
