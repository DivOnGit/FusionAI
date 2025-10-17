# core/ml_intent_model.py
"""
Phase 4B – Step 1: Lightweight ML Intent Classifier

Implements a small scikit-learn text classifier for intent detection.
Uses TF-IDF + LogisticRegression for fast CPU-only inference (<20 ms).

Compatible with async EventBus flow (predict is pure function).

Usage:
    from core.ml_intent_model import MLIntentModel
    model = MLIntentModel()
    model.train(data)
    model.save("models/intent_model.pkl")

    model2 = MLIntentModel.load("models/intent_model.pkl")
    intent, prob = model2.predict("turn on the lights")
"""

from __future__ import annotations
import logging
import joblib
from dataclasses import dataclass
from pathlib import Path
from typing import List, Tuple, Dict, Any
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline

logger = logging.getLogger(__name__)
logging.basicConfig(level=logging.INFO)


@dataclass
class MLIntentModel:
    pipeline: Pipeline
    label_map: Dict[int, str]

    # ---------- TRAINING ----------
    @classmethod
    def train_from_examples(cls, intents_data: List[Dict[str, Any]]) -> "MLIntentModel":
        """
        intents_data = [
            { "intent": "play_music", "examples": ["play despacito", "start music"] },
            { "intent": "device_command", "examples": ["turn off light", "shutdown fan"] },
            ...
        ]
        """
        texts, labels = [], []
        for i, item in enumerate(intents_data):
            intent = item["intent"]
            for ex in item.get("examples", []):
                texts.append(ex.strip().lower())
                labels.append(intent)

        if not texts:
            raise ValueError("No training data provided for MLIntentModel")

        logger.info("Training MLIntentModel on %d examples across %d intents", len(texts), len(set(labels)))

        pipeline = Pipeline([
            ("tfidf", TfidfVectorizer(ngram_range=(1, 2), max_features=5000)),
            ("clf", LogisticRegression(max_iter=400, solver="lbfgs")),
        ])
        pipeline.fit(texts, labels)

        label_map = {i: l for i, l in enumerate(pipeline.classes_)}
        return cls(pipeline=pipeline, label_map=label_map)

    # ---------- PREDICTION ----------
    def predict(self, text: str) -> Tuple[str, float]:
        """
        Predict intent label and confidence for input text.
        Returns (label, probability)
        """
        if not text.strip():
            return "unknown", 0.0

        probs = self.pipeline.predict_proba([text.lower()])[0]
        idx = probs.argmax()
        label = self.pipeline.classes_[idx]
        conf = float(probs[idx])
        return label, conf

    # ---------- SAVE / LOAD ----------
    def save(self, path: str | Path):
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        joblib.dump({"pipeline": self.pipeline, "label_map": self.label_map}, path)
        logger.info("Saved MLIntentModel to %s", path)

    @classmethod
    def load(cls, path: str | Path) -> "MLIntentModel":
        path = Path(path)
        data = joblib.load(path)
        logger.info("Loaded MLIntentModel from %s", path)
        return cls(**data)


# ---------- DEMO ----------
if __name__ == "__main__":
    sample_data = [
        {"intent": "play_music", "examples": ["play despacito", "play music", "start the song"]},
        {"intent": "device_command", "examples": ["turn off the fan", "shutdown computer", "turn on light"]},
        {"intent": "announce", "examples": ["announce meeting at 3pm", "say hello everyone"]},
    ]

    model = MLIntentModel.train_from_examples(sample_data)
    label, conf = model.predict("turn on bedroom light")
    print(f"PREDICTED: {label} ({conf:.2f})")

    model.save("models/intent_model.pkl")
    loaded = MLIntentModel.load("models/intent_model.pkl")
    print("Reloaded:", loaded.predict("play some music"))
