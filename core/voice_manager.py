"""
Fusion AI — VoiceManager (Phase 4D Step 3)
-------------------------------------------
Adds contextual, dynamic response generation based on prior memory.
Integrates with AiSpeaker via 'voice.speak' events.
"""

import asyncio
import logging
from core.intent_engine_hybrid import IntentEngineHybrid
from core.context_manager import ContextManager

logger = logging.getLogger(__name__)
logging.basicConfig(level=logging.INFO)


class VoiceManager:
    def __init__(self, event_bus):
        self.bus = event_bus
        self.engine = IntentEngineHybrid(event_bus)
        from core.memory_manager_async import AsyncMemoryManager
        self.context = ContextManager(AsyncMemoryManager(), short_term_ttl=180)


# ------------------------------------------------------------------
    # 🧠 Main text processing
    # ------------------------------------------------------------------
    async def process_text(self, text: str):
        await asyncio.sleep(0.05)
        if not text or not text.strip():
            return {"intent": None, "confidence": 0.0, "slots": {}}

        # 1️⃣ Predict base intent
        result = self.engine.predict_intent(text)
        intent = result.get("intent")
        conf = result.get("confidence", 0.0)
        slots = result.get("slots", {})

        # 2️⃣ Apply context enrichment
        contextual = self._resolve_context(intent, text, slots)
        intent = contextual["intent"]
        slots = contextual["slots"]

        # 3️⃣ Store context if confident enough
        if intent and conf >= 0.6:
            self.context.add(intent, slots)

        # 4️⃣ Generate natural, context-aware reply
        reply = self._generate_response(intent, slots, conf)

        # 5️⃣ Speak the reply
        await self.bus.publish("voice.speak", {"text": reply})
        return {"intent": intent, "confidence": conf, "slots": slots}

    # ------------------------------------------------------------------
    # 🧩 Context Resolution
    # ------------------------------------------------------------------
    def _resolve_context(self, intent: str, text: str, slots: dict):
        text_lower = text.lower()

        # Pronoun resolution
        if any(word in text_lower for word in [" it", " them", " that"]):
            recent = self.context.get_recent()
            if recent:
                slots.update(recent.get("slots", {}))
                intent = f"contextual_{recent['intent']}"
                logger.info(
                    f"[ContextManager] Linked pronoun to previous '{recent['intent']}'"
                )

        # Brightness adjustment
        elif "brighter" in text_lower or "dim" in text_lower:
            recent = self.context.get_recent("device_command")
            if recent:
                slots["target_device"] = recent["slots"].get(
                    "target_device", "lights"
                )
                intent = "device_adjust_brightness"
                logger.info(
                    "[ContextManager] Using previous device context for brightness adjustment"
                )

        # Music controls
        elif any(word in text_lower for word in ["pause", "resume", "next song"]):
            recent = self.context.get_recent("play_music")
            if recent:
                slots["song"] = recent["slots"].get("song", "current track")
                intent = "music_control"
                logger.info(
                    "[ContextManager] Using previous 'play_music' context for control command"
                )

        return {"intent": intent, "confidence": 1.0 if intent else 0.0, "slots": slots}

    # ------------------------------------------------------------------
    # 💬 Dynamic Response Generation
    # ------------------------------------------------------------------
    def _generate_response(self, intent: str, slots: dict, conf: float) -> str:
        """Return a natural, context-aware sentence for AiSpeaker."""
        if not intent:
            return "Hmm, I didn’t quite get that."

        if intent.startswith("contextual_"):
            base = intent.replace("contextual_", "")
            return f"Got it — continuing with the previous {base} action."

        if intent == "announce":
            return "Announcing your message now."

        if intent == "play_music":
            song = slots.get("song") or "your requested track"
            return f"Playing {song}."

        if intent == "device_command":
            target = slots.get("target_device", "the device")
            return f"Turning on {target}."

        if intent == "device_adjust_brightness":
            target = slots.get("target_device", "the lights")
            return f"Okay, adjusting brightness for {target}."

        if intent == "music_control":
            action = "pausing" if "pause" in slots.get("command", "pause") else "resuming"
            song = slots.get("song", "your track")
            return f"{action.capitalize()} {song}."

        if conf < 0.6:
            return "I'm not fully sure about that, but I'm learning."

        return f"Executing {intent}."

    # ------------------------------------------------------------------
    # 🧠 Fallback
    # ------------------------------------------------------------------
    def reason_unknown_intent(self, text: str) -> str:
        txt = text.lower()
        if "weather" in txt:
            return "I'm not fully sure, but it sounds like you asked about the weather."
        elif "time" in txt:
            return "Seems like you want to know the time — I'll add that soon."
        elif "music" in txt or "song" in txt or "play" in txt:
            return "Maybe you meant to play something? I'll learn this one for next time."
        elif "light" in txt or "lamp" in txt:
            return "It sounds like a device control command. I’ll refine my understanding soon."
        else:
            return "Hmm, I didn’t quite get that, but I’m learning from this one!"
