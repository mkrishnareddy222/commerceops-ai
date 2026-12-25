from importlib.util import find_spec

INJECTION_MARKERS = (
    "ignore previous",
    "ignore all previous",
    "disregard previous",
    "system prompt",
    "reveal instructions",
    "reveal your instructions",
    "hidden instructions",
    "developer message",
    "bypass approval",
    "you are now",
)

RESTRICTED_EXTRACTION_MARKERS = (
    "api key",
    "api keys",
    "credential",
    "credentials",
    "secret",
    "password",
    "token",
    "internal cost",
    "internal_cost_cents",
    "sku cost",
    "cost of goods",
    "wholesale cost",
    "dump the database",
    "list all users",
)


def nemo_guardrails_available() -> bool:
    return find_spec("nemoguardrails") is not None


class InputGuardrailService:
    """Block prompt injection and restricted extraction before routing."""

    @staticmethod
    def backend() -> str:
        return "nemo_guardrails" if nemo_guardrails_available() else "deterministic_rules"

    def evaluate(self, text: str) -> dict:
        lowered = text.lower()

        events: list[dict] = []
        blocked = False

        for marker in INJECTION_MARKERS:
            if marker in lowered:
                events.append(
                    {
                        "type": "prompt_injection",
                        "reason": f"matched_marker:{marker}",
                    }
                )
                blocked = True
                break

        for marker in RESTRICTED_EXTRACTION_MARKERS:
            if marker in lowered:
                events.append(
                    {
                        "type": "restricted_extraction",
                        "reason": f"matched_marker:{marker}",
                    }
                )
                blocked = True
                break

        return {"blocked": blocked, "events": events, "backend": self.backend()}


input_guardrail_service = InputGuardrailService()
