import json
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
TRAINING_PATH = PROJECT_ROOT / "data" / "routing" / "intent_training.json"
OUTPUT_PATH = PROJECT_ROOT / "data" / "routing" / "intent_router.json"


def train_intent_router() -> dict:
    data = json.loads(TRAINING_PATH.read_text(encoding="utf-8"))

    manifest = {
        "training_file": str(TRAINING_PATH),
        "intents": list(data.keys()),
        "example_counts": {
            intent: len(examples)
            for intent, examples in data.items()
        },
        "classifier": "deterministic-keyword-and-token-overlap",
        "confidence_threshold": 0.45,
    }
    OUTPUT_PATH.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return manifest


if __name__ == "__main__":
    print(json.dumps(train_intent_router(), indent=2))
