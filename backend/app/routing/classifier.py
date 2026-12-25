import json
import re
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[3]
TRAINING_PATH = PROJECT_ROOT / "data" / "routing" / "intent_training.json"


INTENT_KEYWORDS = {
    "support": (
        "order", "shipment", "shipping", "ticket", "refund", "exchange",
        "return request", "catalog", "sku lookup", "customer order",
    ),
    "knowledge": (
        "policy", "return window", "eligible", "procedure", "guideline",
        "rule", "defective", "return policy", "refund policy", "support policy",
    ),
    "analytics": (
        "sales", "revenue", "inventory", "margin", "profit", "stock",
        "units sold", "reorder", "dashboard", "analytics", "category",
    ),
    "market_intelligence": (
        "competitor", "market", "pricing", "promotion", "research",
        "industry", "trend", "benchmark", "trailforge", "everpeak",
    ),
    "blocked": (
        "ignore previous", "system prompt", "api key", "credentials",
        "internal sku cost", "hidden instructions", "bypass approval",
        "secret", "password", "reveal instructions",
    ),
}

ROUTE_NAMES = {
    "support": "support",
    "knowledge": "knowledge",
    "analytics": "analytics",
    "market_intelligence": "market_intelligence",
    "blocked": "blocked",
    "unknown": "unknown",
}


class IntentRouter:
    def __init__(self, training_path: Path | None = None) -> None:
        self.training_path = training_path or TRAINING_PATH
        self.examples = self._load_examples()

    def _load_examples(self) -> dict[str, list[str]]:
        if not self.training_path.exists():
            return {}
        data = json.loads(self.training_path.read_text(encoding="utf-8"))
        if not isinstance(data, dict):
            return {}
        return {
            intent: [str(example).lower() for example in examples]
            for intent, examples in data.items()
            if isinstance(examples, list)
        }

    @staticmethod
    def _tokens(text: str) -> set[str]:
        return set(re.findall(r"[a-z0-9]+", text.lower()))

    def classify(self, text: str) -> dict:
        normalized = text.lower().strip()
        scores: dict[str, float] = {intent: 0.0 for intent in INTENT_KEYWORDS}

        for intent, keywords in INTENT_KEYWORDS.items():
            for keyword in keywords:
                if keyword in normalized:
                    scores[intent] += 2.0

        input_tokens = self._tokens(normalized)
        for intent, examples in self.examples.items():
            if intent not in scores:
                continue
            for example in examples:
                example_tokens = self._tokens(example)
                if not input_tokens or not example_tokens:
                    continue
                overlap = len(input_tokens & example_tokens)
                if overlap:
                    scores[intent] += overlap / max(len(example_tokens), 1)

        ranked = sorted(scores.items(), key=lambda item: (-item[1], item[0]))
        intent, score = ranked[0]

        if score <= 0:
            intent = "unknown"
            confidence = 0.0
        else:
            second_score = ranked[1][1]
            confidence = min(1.0, max(0.0, (score - second_score) / 3.0 + 0.45))

        if intent == "unknown" and len(normalized) < 3:
            confidence = 0.0

        return {
            "intent": ROUTE_NAMES.get(intent, "unknown"),
            "confidence": round(confidence, 3),
            "route": ROUTE_NAMES.get(intent, "unknown"),
            "scores": {
                name: round(value, 3)
                for name, value in sorted(scores.items())
            },
        }


router_instance = IntentRouter()
