# tests/test_voice_manager.py
"""
Unit test for VoiceManager behavior using the EventBus.
This uses VoiceManager from core.voice_manager and ensures intents
are republished as expected.

Run with: python -m tests.test_voice_manager
"""
import asyncio
from core.event_bus import EventBus
from core.voice_manager import VoiceManager

async def _run_test():
    bus = EventBus()
    vm = VoiceManager(bus, min_transcript_confidence=0.0)

    received = {}

    async def announce_handler(payload):
        received['announce'] = payload

    async def music_handler(payload):
        received['music'] = payload

    await bus.subscribe('device.announce', announce_handler)
    await bus.subscribe('music.command', music_handler)
    await vm.start()

    # send transcripts
    await bus.publish('voice.transcribed', {'text': 'announce: testing 123', 'confidence': 0.9})
    await bus.publish('voice.transcribed', {'text': 'play hello song', 'confidence': 0.9})
    # allow handlers time to run
    await asyncio.sleep(0.05)

    assert 'announce' in received, "announce intent not produced"
    assert 'music' in received, "play/music intent not produced"

    await vm.stop()
    print("VoiceManager basic intent tests passed")

if __name__ == "__main__":
    asyncio.run(_run_test())
