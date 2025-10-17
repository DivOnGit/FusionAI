"""
AiListener — Simulated STT source for Fusion AI Phase 4C
--------------------------------------------------------
- Publishes 'voice.transcribed' events to the EventBus for valid transcripts.
- Works with adaptive learning feedback loop.
- Exposes both start() and start_listening() for compatibility.
- Supports deterministic wait_finished() for test/demo automation.
"""

import asyncio
import logging
from typing import List, Dict, Any, Optional

logger = logging.getLogger(__name__)
logging.basicConfig(level=logging.INFO)


class AiListener:
    def __init__(
            self,
            event_bus,
            min_confidence: float = 0.0,
            samples: Optional[List[Dict[str, Any]]] = None,
            interval: float = 0.5,
    ):
        self.bus = event_bus
        self.min_conf = min_confidence
        self.interval = interval
        self.samples = samples or [
            {'text': 'announce: Dinner is ready, please join', 'confidence': 0.93},
            {'text': 'play despacito by luis fonsi', 'confidence': 0.88},
            {'text': 'turn off the living room lights', 'confidence': 0.95},
            {'text': 'this is low confidence', 'confidence': 0.4},
            {'text': '', 'confidence': 0.99},
        ]
        self._task: Optional[asyncio.Task] = None
        self._running = False
        self._finished_event = asyncio.Event()

    # ✅ Compatibility alias (so run_voice_demo can call start_listening)
    async def start_listening(self):
        """Alias for start(), for backward compatibility."""
        await self.start()

    async def start(self):
        """Begin publishing simulated transcripts."""
        if self._running:
            return
        self._running = True
        self._finished_event.clear()
        self._task = asyncio.create_task(self._run())
        logger.info("AiListener starting (min_conf=%.2f)", self.min_conf)

    async def stop(self):
        """Stop the listener gracefully."""
        self._running = False
        if self._task:
            try:
                await self._task
            except Exception:
                logger.exception("AiListener stop task error")
            self._task = None
        logger.info("AiListener stopped")

    async def wait_finished(self, timeout: float = None):
        """Wait until the internal samples loop finishes or timeout."""
        try:
            await asyncio.wait_for(self._finished_event.wait(), timeout=timeout)
        except asyncio.TimeoutError:
            logger.info("AiListener.wait_finished timed out after %.2fs", timeout)

    @property
    def is_finished(self) -> bool:
        return self._finished_event.is_set()

    async def _run(self):
        """Simulate reading transcripts and publishing events."""
        try:
            for t in self.samples:
                if not self._running:
                    break
                text = (t.get('text') or "").strip()
                conf = float(t.get('confidence', 1.0))
                if not text:
                    logger.debug("AiListener skipping empty transcript")
                elif conf < self.min_conf:
                    logger.info("AiListener dropping transcript (conf=%.2f < min=%.2f): %s",
                                conf, self.min_conf, text)
                else:
                    payload = {'text': text, 'confidence': conf, 'meta': {'source': 'simulated'}}
                    logger.info("AiListener publishing: %s (conf=%.2f)", text, conf)
                    await self.bus.publish('voice.transcribed', payload)

                await asyncio.sleep(self.interval)
        except Exception:
            logger.exception("AiListener encountered an error in _run")
        finally:
            self._finished_event.set()
            self._running = False
            logger.info("AiListener finished publishing samples")
