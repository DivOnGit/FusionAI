"""
Reliable AiSpeakerLive (COM + Async Safe)
-----------------------------------------
Fixes missing speech output and exit -1 issues on Windows.

Key improvements:
- Proper COM initialization inside executor thread
- Keeps engine alive until playback completes
- Logs available voices and selected one
- Safe shutdown between utterances
"""

import sys, os, asyncio, logging, time, platform
from typing import Dict, Any, Optional

import pyttsx3
from core.event_bus import event_bus

logger = logging.getLogger(__name__)
logging.basicConfig(level=logging.INFO)


class AiSpeakerLive:
    def __init__(self, rate: int = 180, volume: float = 1.0, voice_name: Optional[str] = None):
        self.bus = event_bus
        self.queue: asyncio.Queue[str] = asyncio.Queue()
        self._running = False
        self._worker_task: Optional[asyncio.Task] = None
        self._rate = rate
        self._volume = volume
        self._voice_name = voice_name or "David"  # default Windows voice

    # ---------------- lifecycle ----------------
    async def start(self):
        await self.bus.subscribe("voice.speak", self._on_speak)
        self._running = True
        self._worker_task = asyncio.create_task(self._worker())
        logger.info("[AiSpeakerLive] ✅ Started and subscribed to 'voice.speak'")

    async def stop(self):
        self._running = False
        await self.bus.unsubscribe("voice.speak", self._on_speak)
        if self._worker_task:
            await self._worker_task
        logger.info("[AiSpeakerLive] 🔚 Stopped")

    # ---------------- event handler ----------------
    async def _on_speak(self, payload: Dict[str, Any]):
        """Handles incoming voice.speak events."""
        text = payload.get("text") or payload.get("slots", {}).get("message")
        if not text:
            return
        await self.queue.put(text)
        logger.info(f"[AiSpeakerLive] Enqueued text: {text[:60]}")

    # ---------------- worker ----------------
    async def _worker(self):
        """Async worker consuming queue items one by one."""
        logger.info("[AiSpeakerLive] 🧠 Worker running")
        while self._running or not self.queue.empty():
            try:
                text = await asyncio.wait_for(self.queue.get(), timeout=0.5)
            except asyncio.TimeoutError:
                continue
            await self._speak_isolated(text)
            self.queue.task_done()
        logger.info("[AiSpeakerLive] Worker exiting")

    # ---------------- core speak ----------------
    async def _speak_isolated(self, text: str):
        """Run blocking TTS safely in a background thread."""
        loop = asyncio.get_running_loop()
        await loop.run_in_executor(None, self._tts_run_once, text)

    def _tts_run_once(self, text: str):
        """Thread-safe COM-initialized TTS."""
        try:
            # Initialize COM for Windows
            if sys.platform.startswith("win"):
                import pythoncom
                pythoncom.CoInitialize()

            logger.info(f"[AiSpeakerLive] 🔊 Preparing to speak: {text}")
            logger.info(f"[AiSpeakerLive] System: {platform.system()} | Python: {platform.python_version()}")

            engine = pyttsx3.init(driverName='sapi5' if sys.platform.startswith('win') else None)
            engine.setProperty("rate", self._rate)
            engine.setProperty("volume", self._volume)

            # Log available voices
            voices = engine.getProperty("voices")
            logger.info(f"[AiSpeakerLive] Available voices: {[v.name for v in voices]}")

            # Try selecting voice
            selected_voice = None
            for v in voices:
                if self._voice_name.lower() in v.name.lower():
                    engine.setProperty("voice", v.id)
                    selected_voice = v.name
                    break
            if selected_voice:
                logger.info(f"[AiSpeakerLive] Using voice: {selected_voice}")
            else:
                logger.warning(f"[AiSpeakerLive] No match for '{self._voice_name}', using default voice.")

            # Slight delay helps COM stability
            time.sleep(0.05)
            engine.say(text)
            engine.runAndWait()
            time.sleep(0.05)

            # Clean shutdown
            engine.stop()
            del engine

            if sys.platform.startswith("win"):
                try:
                    pythoncom.CoUninitialize()
                except Exception:
                    pass

            logger.info(f"[AiSpeakerLive] ✅ Finished speaking: {text}")

        except Exception as e:
            logger.exception(f"[AiSpeakerLive] ⚠️ TTS error: {e}")

    # ---------------- helper ----------------
    async def say(self, text: str):
        """Manual trigger for speaking text."""
        await self.bus.publish("voice.speak", {"text": text})


# ---------------- test block ----------------
if __name__ == "__main__":
    async def main():
        spk = AiSpeakerLive(rate=175, volume=1.0, voice_name="David")
        await spk.start()
        await event_bus.publish("voice.speak", {"text": "Testing voice output for Fusion AI."})
        await asyncio.sleep(1)
        await event_bus.publish("voice.speak", {"text": "This is the new COM safe speaker module."})

        # Wait until the queue is empty
        while not spk.queue.empty():
            await asyncio.sleep(0.3)
        await asyncio.sleep(1)
        await spk.stop()

    asyncio.run(main())
