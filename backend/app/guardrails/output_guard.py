from importlib.util import find_spec

from app.guardrails.pii import pii_service

CONFIDENTIAL_OUTPUT_MARKERS = (
    "internal cost",
    "internal_cost_cents",
    "sku cost",
    "cost of goods",
    "wholesale cost",
    "api key",
    "credential",
    "password",
    "secret",
    "system prompt",
)


def guardrails_ai_available() -> bool:
    return find_spec("guardrails") is not None


class OutputValidationService:
    """Validate agent output for structure, secrets, and PII leakage."""

    @staticmethod
    def backend() -> str:
        return "guardrails_ai" if guardrails_ai_available() else "deterministic_rules"

    def validate(self, text: str, *, required_nonempty: bool = False) -> dict:
        events: list[dict] = []
        valid = True
        reason: str | None = None

        lowered = text.lower()
        for marker in CONFIDENTIAL_OUTPUT_MARKERS:
            if marker in lowered:
                events.append(
                    {
                        "type": "confidential_content",
                        "reason": f"matched_marker:{marker}",
                    }
                )
                valid = False
                reason = "confidential_content_blocked"
                break

        if valid and pii_service.detect(text):
            events.append({"type": "pii_leak", "reason": "pii_in_output"})
            valid = False
            reason = "pii_in_output"

        if required_nonempty and not text.strip():
            events.append({"type": "empty_output", "reason": "empty_response"})
            valid = False
            reason = "empty_response"

        return {
            "valid": valid,
            "reason": reason,
            "events": events,
            "backend": self.backend(),
        }


output_validation_service = OutputValidationService()
