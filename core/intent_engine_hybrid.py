"""
Phase 4C — Hybrid Intent Engine with Auto-Reloading ML Model
-------------------------------------------------------------
Adds:
  - .predict_intent() API for direct intent inference
  - Automatic ML model reload if 'intent_model.pkl' changes

Monitors the file timestamp in background or on-demand call to reload().
"""

import asyncio
import logging
import os
from typing import Any, Dict, Optional
from core.intent_engine import IntentEngine, IntentMatch, build_default_engine
from core.ml_intent_model import MLIntentModel

logger = logging.getLogger(__name__)
logging.basicConfig(level=logging.INFO)


class IntentEngineHybrid(IntentEngine):
    def __init__(
            self,
            event_bus: Any,
            ml_model: Optional[MLIntentModel] = None,
            model_path: str = "models/intent_model.pkl",
            rule_min_conf: float = 0.6,
            min_confidence: float = 0.3,
    ):
        super().__init__(event_bus=event_bus, min_confidence=min_confidence)
        self.rule_min_conf = rule_min_conf
        self.model_path = model_path
        self.ml_model = ml_model
        self._last_model_mtime = 0.0

        # Load model at startup if available
        self._try_load_model()
        logger.info(
            "IntentEngineHybrid initialized (rule_min=%.2f, min_conf=%.2f)",
            rule_min_conf,
            min_confidence,
        )

    # ----------------------------------------------------------------------
    # 🔁 Auto-Reload Logic
    # ----------------------------------------------------------------------
    def _try_load_model(self):
        """Attempt to load ML model if file exists."""
        if not os.path.exists(self.model_path):
            logger.warning(f"[HybridEngine] ML model not found at {self.model_path}")
            return

        try:
            current_mtime = os.path.getmtime(self.model_path)
            if current_mtime != self._last_model_mtime:
                self.ml_model = MLIntentModel.load(self.model_path)
                self._last_model_mtime = current_mtime
                logger.info(f"[HybridEngine] 🔄 ML model reloaded from {self.model_path}")
        except Exception as e:
            logger.error(f"[HybridEngine] ❌ Failed to reload model: {e}")

    async def watch_model_file(self, interval: float = 5.0):
        """
        Background task that periodically checks for model updates.
        Can be awaited in the main event loop.
        """
        while True:
            await asyncio.sleep(interval)
            self._try_load_model()

    # ----------------------------------------------------------------------
    # 🧠 Direct Intent Prediction API
    # ----------------------------------------------------------------------
    def predict_intent(self, text: str) -> Dict[str, Any]:
        """Directly classify a text string and return structured result."""
        self._try_load_model()  # ensure up-to-date model
        text = (text or "").strip()
        if not text:
            return {"intent": None, "confidence": 0.0, "slots": {}}

        # 1️⃣ Rule-based
        rule_match: Optional[IntentMatch] = super().parse(text, 1.0)

        if rule_match and rule_match.confidence >= self.rule_min_conf:
            return {
                "intent": rule_match.intent.name,
                "confidence": rule_match.confidence,
                "slots": rule_match.slots,
            }

        # 2️⃣ ML fallback
        if not self.ml_model:
            return {
                "intent": rule_match.intent.name if rule_match else None,
                "confidence": rule_match.confidence if rule_match else 0.0,
                "slots": rule_match.slots if rule_match else {},
            }

        ml_label, ml_conf = self.ml_model.predict(text)

        # 3️⃣ Combine results
        if rule_match:
            if rule_match.confidence >= ml_conf:
                final_intent = rule_match.intent.name
                final_conf = rule_match.confidence
                slots = rule_match.slots
            else:
                final_intent = ml_label
                final_conf = max(rule_match.confidence, 0.8 * ml_conf)
                slots = rule_match.slots
        else:
            final_intent = ml_label
            final_conf = ml_conf
            slots = {}

        return {"intent": final_intent, "confidence": final_conf, "slots": slots}

    # ----------------------------------------------------------------------
    # 🔔 Event-based handler (unchanged)
    # ----------------------------------------------------------------------
    async def handle_transcript(self, transcript_event: Dict[str, Any]):
        text = (transcript_event.get("text") or "").strip()
        conf = float(transcript_event.get("confidence", 1.0))
        if not text:
            return

        # 1️⃣ Rule-based
        rule_match: Optional[IntentMatch] = super().parse(text, conf)

        if rule_match and rule_match.confidence >= self.rule_min_conf:
            await self._publish(rule_match, transcript_event)
            return

        # 2️⃣ ML fallback
        self._try_load_model()
        if not self.ml_model:
            if rule_match:
                await self._publish(rule_match, transcript_event)
            else:
                await self.event_bus.publish("intent.unknown", {"raw": transcript_event})
            return

        ml_label, ml_conf = self.ml_model.predict(text)

        # 3️⃣ Combine (priority to higher confidence)
        final_label, final_conf = ml_label, ml_conf
        if rule_match:
            if rule_match.confidence >= ml_conf:
                final_label = rule_match.intent.name
                final_conf = rule_match.confidence
            else:
                final_conf = max(rule_match.confidence, 0.8 * ml_conf)

        # locate intent definition
        intent_def = None
        if rule_match and rule_match.intent.name == final_label:
            intent_def = rule_match.intent
        else:
            for i in self._intents:
                if i.name == final_label:
                    intent_def = i
                    break

        if not intent_def:
            await self.event_bus.publish("intent.unknown", {"raw": transcript_event})
            return

        hybrid_match = IntentMatch(
            intent=intent_def,
            confidence=final_conf,
            slots=rule_match.slots if rule_match else {},
            matched_text=text,
        )
        await self._publish(hybrid_match, transcript_event)

    async def _publish(self, match: IntentMatch, raw_event: Dict[str, Any]):
        payload = {
            "intent": match.intent.name,
            "event": match.intent.event,
            "confidence": match.confidence,
            "slots": match.slots,
            "raw": raw_event,
        }
        await self.event_bus.publish(match.intent.event, payload)
        await self.event_bus.publish("intent.matched", payload)
