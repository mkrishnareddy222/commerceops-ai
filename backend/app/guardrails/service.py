"""Facade for the safety stages used by the supervisor and specialist agents."""

from app.guardrails.input_guard import (
    input_guardrail_service,
    nemo_guardrails_available,
)
from app.guardrails.output_guard import (
    guardrails_ai_available,
    output_validation_service,
)
from app.guardrails.pii import pii_service, presidio_available


def evaluate_input(text: str) -> dict:
    return input_guardrail_service.evaluate(text)


def redact_pii(text: str) -> str:
    return pii_service.redact(text)


def pii_report(text: str) -> dict:
    return pii_service.redaction_report(text)


def validate_output(text: str, *, required_nonempty: bool = False) -> dict:
    return output_validation_service.validate(
        text,
        required_nonempty=required_nonempty,
    )


def integration_status() -> dict:
    return {
        "pii": "presidio" if presidio_available() else "regex_fallback",
        "input_guardrails": (
            "nemo_guardrails" if nemo_guardrails_available() else "deterministic_rules"
        ),
        "output_validation": (
            "guardrails_ai"
            if guardrails_ai_available()
            else "deterministic_rules"
        ),
    }
