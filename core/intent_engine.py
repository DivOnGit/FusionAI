# core/intent_engine.py
"""
Lightweight rule-based IntentEngine (Phase 4A base) adapted to core.EventBus async API.

- register_intent(name, event, pattern_strs, examples, priority)
- parse(text, transcript_confidence) -> best match
- handle_transcript(transcript_event) -> publishes intent event + intent.matched
"""
import asyncio
import re
import logging
from dataclasses import dataclass, field
from typing import Pattern, List, Dict, Optional, Any, Tuple

logger = logging.getLogger(__name__)
logging.basicConfig(level=logging.INFO)


@dataclass
class IntentDef:
    name: str
    event: str
    patterns: List[Pattern]
    examples: List[str] = field(default_factory=list)
    priority: int = 0


@dataclass
class IntentMatch:
    intent: IntentDef
    confidence: float
    slots: Dict[str, str]
    matched_text: str


class IntentEngine:
    def __init__(self, event_bus: Any, min_confidence: float = 0.2):
        """
        event_bus: must implement async publish(event_name: str, payload: dict)
        """
        self.event_bus = event_bus
        self._intents: List[IntentDef] = []
        self.min_confidence = min_confidence

    def register_intent(self, name: str, event: str, pattern_strs: List[str], examples: Optional[List[str]] = None, priority: int = 0):
        compiled = [re.compile(p, re.IGNORECASE) for p in pattern_strs]
        intent = IntentDef(name=name, event=event, patterns=compiled, examples=examples or [], priority=priority)
        self._intents.append(intent)
        logger.info("IntentEngine: registered intent '%s' -> event '%s'", name, event)

    def _score_match(self, text: str, pat: Pattern) -> Tuple[bool, float, Dict[str, str]]:
        m = pat.search(text)
        if not m:
            return False, 0.0, {}
        matched = m.group(0)
        base = min(1.0, len(matched) / max(1, len(text)))
        boost = 0.08 if pat.pattern.startswith('^') else 0.0
        slots = {k: v for k, v in m.groupdict().items() if v}
        return True, base + boost, slots

    def parse(self, text: str, transcript_confidence: float = 1.0) -> Optional[IntentMatch]:
        if transcript_confidence < self.min_confidence:
            logger.debug("IntentEngine: transcript confidence %.2f below min %.2f", transcript_confidence, self.min_confidence)
            return None

        candidates: List[IntentMatch] = []
        for intent in self._intents:
            for pat in intent.patterns:
                ok, score, slots = self._score_match(text, pat)
                if not ok:
                    continue
                confidence = score * transcript_confidence
                candidates.append(IntentMatch(intent=intent, confidence=confidence, slots=slots, matched_text=pat.pattern))

        if not candidates:
            return None

        candidates.sort(key=lambda c: (c.confidence, c.intent.priority), reverse=True)
        best = candidates[0]
        logger.debug("IntentEngine: best match '%s' (conf=%.3f)", best.intent.name, best.confidence)
        return best

    async def handle_transcript(self, transcript_event: Dict[str, Any]):
        text = (transcript_event.get('text') or "").strip()
        conf = float(transcript_event.get('confidence', 1.0))
        if not text:
            logger.debug("IntentEngine: empty transcript, ignoring")
            return

        match = self.parse(text, conf)
        if not match:
            await self.event_bus.publish('intent.unknown', {'raw': transcript_event})
            return

        payload = {
            'intent': match.intent.name,
            'event': match.intent.event,
            'confidence': match.confidence,
            'slots': match.slots,
            'raw': transcript_event,
            'matched_pattern': match.matched_text,
        }
        # publish mapped event and an observability event
        await self.event_bus.publish(match.intent.event, payload)
        await self.event_bus.publish('intent.matched', payload)


def build_default_engine(event_bus):
    engine = IntentEngine(event_bus=event_bus, min_confidence=0.2)

    engine.register_intent(
        name='announce',
        event='device.announce',
        pattern_strs=[r'^announce:\s*(?P<message>.+)$', r'^say\s+(?P<message>.+)$', r'\bannounce\b.*(?P<message>.+)$'],
        examples=['announce: dinner is ready', 'say hello everyone'],
        priority=20,
    )

    engine.register_intent(
        name='play_music',
        event='music.command',
        pattern_strs=[r'\bplay\b\s+(?P<query>.+)', r'^play\s+(?P<query>.+)', r'\bplay music\b'],
        examples=['play despacito', 'play some jazz'],
        priority=15,
    )

    engine.register_intent(
        name='device_command',
        event='device.command',
        pattern_strs=[r'\b(turn off|stop|shutdown|turn down|turn on)\b(?: the )?(?P<target>.+)?'],
        examples=['turn off the lights', 'stop music'],
        priority=10,
    )

    engine.register_intent(
        name='query',
        event='assistant.query',
        pattern_strs=[r'\bwhat\b.*\btime\b', r'\bwho\b.*', r'\bhow\b.*'],
        examples=['what time is it', 'who won the match'],
        priority=5,
    )

    return engine
