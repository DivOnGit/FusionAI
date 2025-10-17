"""
Phase 2 — Voice I/O Modules


Files created (suggested):
- modules/ai_listener.py
- modules/ai_speaker.py
- core/voice_manager.py


How to run (quick start):
1. Put the files under the repo paths listed above.
2. Example quick-run script (save as run_voice_demo.py):


```python
import logging
from modules.ai_listener import SimulatedListener, SpeechRecognitionListener
from modules.ai_speaker import QueueSpeaker, Pyttx3EngineWrapper
from core.voice_manager import VoiceManager


logging.basicConfig(level=logging.INFO)


# choose simulated listener for offline testing
listener = SimulatedListener(event_callback=lambda t: None)
# choose tts engine if pyttsx3 installed; else fallback to simulated behavior
tts_wrapper = Pyttx3EngineWrapper()
speaker = QueueSpeaker(tts_engine=tts_wrapper if tts_wrapper.engine else None)


vm = VoiceManager(listener, speaker)
vm.start()


# simulate user speaking
listener.inject_test_utterance("Hello Fusion")
listener.inject_test_utterance("What's the weather today?")


# let it run briefly
import time
time.sleep(4)


vm.stop()
```


Notes & next steps:
- Replace SimulatedListener with SpeechRecognitionListener for real STT.
- Add VAD (voice activity detection) or endpointing for better phrase detection.
- Integrate EventBus instead of direct callback (if you prefer publish/subscribe architecture).
- Add unit tests for each component (inject_test_utterance is provided to make testing easy).
  """