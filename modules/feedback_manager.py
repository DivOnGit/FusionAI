import json
import os
from datetime import datetime
from typing import Any, Dict


class FeedbackManager:
    def __init__(self, filepath: str = "data/feedback_log.json"):
        self.filepath = filepath
        os.makedirs(os.path.dirname(filepath), exist_ok=True)

        # Initialize file if missing
        if not os.path.exists(filepath):
            with open(filepath, "w", encoding="utf-8") as f:
                json.dump([], f, indent=4)

    def log_feedback(self, text: str, confidence: float, extra: Dict[str, Any] | None = None):
        entry = {
            "timestamp": datetime.now().isoformat(timespec="seconds"),
            "text": text,
            "confidence": round(confidence, 3),
            "status": "unlabeled",
        }
        if extra:
            entry.update(extra)

        try:
            with open(self.filepath, "r+", encoding="utf-8") as f:
                data = json.load(f)
                data.append(entry)
                f.seek(0)
                json.dump(data, f, indent=4)
                f.truncate()
        except Exception as e:
            print(f"[FeedbackManager] ❌ Failed to log feedback: {e}")

        return entry
