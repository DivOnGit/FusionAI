# modules/ai_speaker.py
"""
AiSpeaker - sequential playback module.

- Subscribes to 'voice.speak' and enqueues messages.
- Runs a single background worker that plays messages in FIFO order.
- Playback is simulated with prints + asyncio.sleep; optional pyttsx3 TTS support.
"""
import asyncio
import logging
from typing import Dict, Any

logger = logging.getLogger(__name__)
logging.basicConfig(level=logging.INFO)


class AiSpeaker:
    def __init__(self, event_bus, use_tts: bool = False):
        self.bus = event_bus
        self.queue: asyncio.Queue = asyncio.Queue()
        self._worker_task = None
        self._running = False
        self.use_tts = use_tts
        self._tts_engine = None  # placeholder if you later enable pyttsx3

    async def start(self):
        await self.bus.subscribe('voice.speak', self._on_speak)
        self._running = True
        self._worker_task = asyncio.create_task(self._worker())
        logger.info("AiSpeaker started and subscribed to 'voice.speak'")

    async def stop(self):
        await self.bus.unsubscribe('voice.speak', self._on_speak)
        self._running = False
        if self._worker_task:
            await self._worker_task
            self._worker_task = None
        logger.info("AiSpeaker stopped (queue drained)")

    async def _on_speak(self, payload: Dict[str, Any]):
        await self.queue.put(payload)
        logger.info("AiSpeaker enqueued: %s", payload.get('text'))

    async def _worker(self):
        logger.info("AiSpeaker worker running")
        while self._running or not self.queue.empty():
            try:
                payload = await asyncio.wait_for(self.queue.get(), timeout=0.5)
            except asyncio.TimeoutError:
                continue

            text = payload.get('text') or payload.get('slots', {}).get('message') or "<empty>"
            logger.info("AiSpeaker playing: %s", text)

            # simulate playback (non-blocking)
            await asyncio.sleep(min(2.5, max(0.3, len(text) / 25.0)))

            logger.info("AiSpeaker finished: %s", text)
            self.queue.task_done()
        logger.info("AiSpeaker worker exiting")
