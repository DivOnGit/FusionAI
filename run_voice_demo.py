"""
Fusion AI — Phase 6 (Echo Demo)
-------------------------------
You speak → it transcribes → it repeats your words aloud.
"""

import asyncio
import os
import traceback
from typing import Dict, Any
from core.event_bus import event_bus

try:
    from modules.ai_listener_live import AiListenerLive as _AiListenerImpl
    LIVE_LISTENER = True
except Exception:
    from modules.ai_listener import AiListener as _AiListenerImpl
    LIVE_LISTENER = False

try:
    from modules.ai_speaker_live import AiSpeakerLive as _AiSpeakerImpl
    LIVE_SPEAKER = True
except Exception:
    from modules.ai_speaker import AiSpeaker as _AiSpeakerImpl
    LIVE_SPEAKER = False


async def safe_subscribe(bus, event_name: str, callback):
    try:
        await bus.subscribe(event_name, callback)
    except Exception:
        try:
            bus.subscribe(event_name, callback)
        except Exception as e:
            print(f"[run_voice_demo] Failed to subscribe to {event_name}: {e}")


async def main():
    print("\n[run_voice_demo] 🚀 Running Fusion AI (Echo Mode)\n")

    # ------------------------------
    # Initialize listener & speaker
    # ------------------------------
    if LIVE_LISTENER:
        print("[run_voice_demo] Using live AiListener (microphone-based)")
        listener = _AiListenerImpl(
            model_dir=os.getenv("VOSK_MODEL_PATH", "models/vosk-model-small-en-us-0.15")
        )
    else:
        print("[run_voice_demo] Using simulated AiListener")
        listener = _AiListenerImpl(event_bus)

    if LIVE_SPEAKER:
        print("[run_voice_demo] Using live AiSpeaker (real TTS)")
        speaker = _AiSpeakerImpl()
    else:
        print("[run_voice_demo] Using simulated AiSpeaker")
        try:
            speaker = _AiSpeakerImpl(event_bus)
        except TypeError:
            speaker = _AiSpeakerImpl()

    # ------------------------------
    # Event Handlers
    # ------------------------------
    async def handle_transcription(payload: Dict[str, Any]):
        text = (payload.get("text") or "").strip()
        meta = payload.get("meta", {}) or {}

        if not text:
            return

        # Ignore dummy or partial text
        if text.startswith("<audio") or meta.get("partial"):
            return

        print(f"\n🎙 You said → {text}")
        print(f"[run_voice_demo] DEBUG: publishing to 'voice.speak'")

        try:
            await speaker.say(f"You said: {text}")
        except Exception as e:
            print(f"[run_voice_demo] ERROR while speaker.say: {e}")
            await event_bus.publish("voice.speak", {"text": f"You said: {text}"})

    await safe_subscribe(event_bus, "voice.transcribed", handle_transcription)

    # ------------------------------
    # Start components
    # ------------------------------
    try:
        await speaker.start()
    except Exception:
        print("[run_voice_demo] speaker.start failed:")
        traceback.print_exc()

    # Double-ensure subscription
    try:
        await event_bus.subscribe("voice.speak", speaker._on_speak)
    except Exception:
        pass

    try:
        if hasattr(listener, "start_listening"):
            await listener.start_listening()
        else:
            await listener.start()
    except Exception:
        print("[run_voice_demo] listener.start failed:")
        traceback.print_exc()
        return

    print("\n🎧 Echo mode live — say something! (Ctrl+C to quit)\n")

    try:
        while True:
            await asyncio.sleep(0.5)
    except KeyboardInterrupt:
        print("\n[run_voice_demo] ✋ Interrupted — shutting down...")

    # ------------------------------
    # Graceful shutdown
    # ------------------------------
    try:
        if hasattr(listener, "stop"):
            await listener.stop()
    except Exception:
        traceback.print_exc()

    try:
        if hasattr(speaker, "stop"):
            await speaker.stop()
    except Exception:
        traceback.print_exc()

    print("\n[run_voice_demo] ✅ Shutdown complete.\n")


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except Exception:
        print("[run_voice_demo] Fatal error:")
        traceback.print_exc()
