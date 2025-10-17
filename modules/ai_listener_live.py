"""
Reliable AiListenerLive
-----------------------
Listens to microphone input via sounddevice,
converts speech to text offline using Vosk,
and publishes 'voice.transcribed' events.
"""

import sys, os, asyncio, json, queue, logging, sounddevice as sd
from vosk import Model, KaldiRecognizer
from core.event_bus import event_bus

logger = logging.getLogger(__name__)
logging.basicConfig(level=logging.INFO)


# ----------------------------------------------------------------------
# Dummy recognizer (for fallback if model fails)
# ----------------------------------------------------------------------
class DummySTT:
    def __init__(self):
        logger.warning("[AiListenerLive] ⚠️ DummySTT active (no real recognition)")
    def recognize(self, data):
        return {"text": f"<audio {len(data)} bytes>"}


# ----------------------------------------------------------------------
# Main listener
# ----------------------------------------------------------------------
class AiListenerLive:
    def __init__(self, model_dir="models/vosk-model-small-en-us-0.15", samplerate=16000):
        self.model_dir = model_dir
        self.samplerate = samplerate
        self.recognizer = None
        self.q = queue.Queue()
        self._running = False
        self.bus = event_bus

    # -----------------------------------------------------
    def _resolve_model_path(self) -> str:
        """Find correct Vosk model folder (handles nested dirs)."""
        if not os.path.exists(self.model_dir):
            raise FileNotFoundError(f"Model path not found: {self.model_dir}")

        def is_valid_model(path):
            return all(os.path.isdir(os.path.join(path, d)) for d in ("am", "conf", "graph"))

        # Direct folder valid?
        if is_valid_model(self.model_dir):
            return self.model_dir

        # Check nested dirs
        for root, dirs, _ in os.walk(self.model_dir):
            for d in dirs:
                candidate = os.path.join(root, d)
                if is_valid_model(candidate):
                    logger.info(f"[AiListenerLive] ✅ Auto-detected nested model folder: {candidate}")
                    return candidate

        raise FileNotFoundError("No valid Vosk model structure found inside model_dir.")

    # -----------------------------------------------------
    async def start(self):
        """Start microphone listener."""
        try:
            model_path = self._resolve_model_path()
            model = Model(model_path)
            self.recognizer = KaldiRecognizer(model, self.samplerate)
            logger.info(f"[AiListenerLive] ✅ Loaded Vosk model from: {model_path}")
        except Exception as e:
            logger.error(f"[AiListenerLive] ❌ Failed to load Vosk model: {e}")
            self.recognizer = DummySTT()

        # Launch listener thread
        self._running = True
        loop = asyncio.get_running_loop()
        loop.run_in_executor(None, self._listen_loop)
        logger.info("[AiListenerLive] 🎧 Listening started")

    # -----------------------------------------------------
    def _callback(self, indata, frames, time_, status):
        """Sounddevice audio callback."""
        if status:
            logger.warning(f"[AiListenerLive] Mic stream warning: {status}")
        self.q.put(bytes(indata))

    # -----------------------------------------------------
    def _listen_loop(self):
        """Runs continuously in a separate thread to process mic input."""
        try:
            with sd.RawInputStream(samplerate=self.samplerate,
                                   blocksize=8000,
                                   dtype="int16",
                                   channels=1,
                                   callback=self._callback):
                logger.info("[AiListenerLive] Mic stream open — waiting for speech...")
                while self._running:
                    data = self.q.get()
                    if not data:
                        continue

                    try:
                        if isinstance(self.recognizer, DummySTT):
                            result = self.recognizer.recognize(data)
                        else:
                            if self.recognizer.AcceptWaveform(data):
                                result = json.loads(self.recognizer.Result())
                            else:
                                result = json.loads(self.recognizer.PartialResult())

                        text = result.get("text", "").strip()
                        if text:
                            asyncio.run(self.bus.publish("voice.transcribed", {"text": text}))
                    except Exception as e:
                        logger.error(f"[AiListenerLive] Recognition error: {e}")
        except Exception as e:
            logger.error(f"[AiListenerLive] ❌ Mic error: {e}")

    # -----------------------------------------------------
    async def stop(self):
        """Stop microphone listener."""
        self._running = False
        logger.info("[AiListenerLive] 🔚 Listener stopped")
