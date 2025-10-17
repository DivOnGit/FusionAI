"""
Fusion AI — Feedback Labeling Tool (Phase 4C Step 4)
----------------------------------------------------
CLI-based utility for reviewing uncertain/unknown utterances
recorded by FeedbackManager and labeling them with the correct intent.

Usage:
  python core/tools/label_feedback.py

Outputs:
  - Updates data/feedback_log.json in-place with labeled intents
  - Optionally exports labeled samples to data/labeled_feedback.json
"""

import json
import os
from datetime import datetime

# --- Automatically detect root directory ---
PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "../.."))
DATA_DIR = os.path.join(PROJECT_ROOT, "data")

FEEDBACK_PATH = os.path.join(DATA_DIR, "feedback_log.json")
LABELED_EXPORT_PATH = os.path.join(DATA_DIR, "labeled_feedback.json")


def load_feedback():
    """Load the feedback log from the root data directory."""
    if not os.path.exists(FEEDBACK_PATH):
        print("❌ No feedback_log.json found. Run Fusion AI once to collect samples first.")
        print(f"(Expected at: {FEEDBACK_PATH})")
        return []
    try:
        with open(FEEDBACK_PATH, "r", encoding="utf-8") as f:
            content = f.read().strip()
            if not content:
                print("⚠️ feedback_log.json was empty — initializing new list.")
                return []
            return json.loads(content)
    except json.JSONDecodeError:
        print("⚠️ feedback_log.json contained invalid JSON — resetting.")
        return []


def save_feedback(data):
    """Save updated feedback log back to file."""
    os.makedirs(DATA_DIR, exist_ok=True)
    with open(FEEDBACK_PATH, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=4)
    print(f"💾 feedback_log.json updated at {FEEDBACK_PATH}")


def export_labeled(data):
    """Export only labeled entries for retraining."""
    labeled = [d for d in data if d.get("status") == "labeled"]
    if not labeled:
        print("⚠️ No labeled entries found yet.")
        return
    os.makedirs(DATA_DIR, exist_ok=True)
    with open(LABELED_EXPORT_PATH, "w", encoding="utf-8") as f:
        json.dump(labeled, f, indent=4)
    print(f"✅ Exported {len(labeled)} labeled samples → {LABELED_EXPORT_PATH}")


def label_feedback():
    """Main labeling loop."""
    data = load_feedback()
    if not data:
        return

    unlabeled = [d for d in data if d.get("status") != "labeled"]
    if not unlabeled:
        print("🎉 All feedback entries are already labeled.")
        return

    print(f"\n🧠 Starting feedback labeling session ({len(unlabeled)} entries pending)...\n")

    for entry in unlabeled:
        print(f"\n🗣️ Text: {entry['text']}")
        print(f"   Confidence: {entry['confidence']}")
        intent = input("👉 Enter correct intent label (or leave blank to skip): ").strip()

        if not intent:
            print("⏭️ Skipped.")
            continue

        entry["intent"] = intent
        entry["status"] = "labeled"
        entry["labeled_at"] = datetime.now().isoformat(timespec="seconds")

        print(f"✅ Labeled as '{intent}'")

    save_feedback(data)
    export_labeled(data)
    print("\n🏁 Labeling session complete.")


if __name__ == "__main__":
    label_feedback()
