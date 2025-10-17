# modules/voice_logger.py
"""
VoiceLogger – logs each valid transcript to console and to logs/voice_log.txt (async-friendly).

Subscribes to 'voice.transcribed' and writes timestamped lines.
Uses asyncio.to_thread for non-blocking file IO.
"""
import asyncio
import logging
from datetime import datetime
from pathlib import Path
from typing import Dict, Any

logger = logging.getLogger(__name__)
logging.basicConfig(level=logging.INFO)

LOG_DIR = Path("logs")
LOG_DIR.mkdir(parents=True, exist_ok=True)
VOICE_LOG = LOG_DIR / "voice_log.txt"


class VoiceLogger:
    def __init__(self, event_bus):
        self.bus = event_bus

    async def start(self):
        await self.bus.subscribe('voice.transcribed', self._on_transcribed)
        logger.info("VoiceLogger started and subscribed to 'voice.transcribed'")

    async def stop(self):
        await self.bus.unsubscribe('voice.transcribed', self._on_transcribed)
        logger.info("VoiceLogger stopped")

    async def _on_transcribed(self, payload: Dict[str, Any]):
        text = payload.get('text', '')
        conf = payload.get('confidence', 0.0)
        ts = datetime.utcnow().isoformat() + "Z"
        line = f"{ts} | conf={conf:.2f} | {text}\n"

        logger.info("VoiceLogger: %s", line.strip())
        # non-blocking file write
        await asyncio.to_thread(self._append_line, line)

    @staticmethod
    def _append_line(line: str):
        with VOICE_LOG.open("a", encoding="utf-8") as f:
            f.write(line)
