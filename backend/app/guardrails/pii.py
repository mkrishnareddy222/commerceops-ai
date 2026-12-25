import re
from importlib.util import find_spec

EMAIL_PATTERN = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
SSN_PATTERN = re.compile(r"\b\d{3}-\d{2}-\d{4}\b")
CARD_PATTERN = re.compile(r"\b(?:\d[ -]?){13,19}\b")
PHONE_PATTERN = re.compile(r"\b(?:\+1[- ]?)?\(?\d{3}\)?[- ]\d{3}[- ]\d{4}\b")

REGEX_ENTITY_RULES = (
    ("EMAIL_ADDRESS", EMAIL_PATTERN, "[EMAIL_REDACTED]"),
    ("US_SSN", SSN_PATTERN, "[SSN_REDACTED]"),
    ("CREDIT_CARD", CARD_PATTERN, "[CARD_REDACTED]"),
    ("PHONE_NUMBER", PHONE_PATTERN, "[PHONE_REDACTED]"),
)


def presidio_available() -> bool:
    return find_spec("presidio_analyzer") is not None and (
        find_spec("presidio_anonymizer") is not None
    )


class PresidioRedactor:
    """Presidio-backed redaction used when the optional packages are installed."""

    def __init__(self) -> None:
        from presidio_analyzer import AnalyzerEngine
        from presidio_anonymizer import AnonymizerEngine

        self._analyzer = AnalyzerEngine()
        self._anonymizer = AnonymizerEngine()

    def redact(self, text: str) -> str:
        results = self._analyzer.analyze(text=text, language="en")
        if not results:
            return text
        anonymized = self._anonymizer.anonymize(
            text=text,
            analyzer_results=results,
            replacements={
                "EMAIL_ADDRESS": "[EMAIL_REDACTED]",
                "US_SSN": "[SSN_REDACTED]",
                "CREDIT_CARD": "[CARD_REDACTED]",
                "PHONE_NUMBER": "[PHONE_REDACTED]",
                "PERSON": "[NAME_REDACTED]",
                "IBAN_CODE": "[IBAN_REDACTED]",
                "LOCATION": "[LOCATION_REDACTED]",
            },
        )
        return anonymized.text


class RegexRedactor:
    """Deterministic fallback redaction with Presidio-compatible entity names."""

    def redact(self, text: str) -> str:
        redacted = text
        for _, pattern, placeholder in REGEX_ENTITY_RULES:
            redacted = pattern.sub(placeholder, redacted)
        return redacted


class PIIRedactionService:
    """Redact PII before prompts, logs, and traces are produced."""

    def __init__(self) -> None:
        self._presidio: PresidioRedactor | None = None
        if presidio_available():
            try:
                self._presidio = PresidioRedactor()
            except Exception:
                self._presidio = None

    @staticmethod
    def backend() -> str:
        return "presidio" if presidio_available() else "regex_fallback"

    def redact(self, text: str) -> str:
        if self._presidio is not None:
            try:
                return self._presidio.redact(text)
            except Exception:
                pass
        return RegexRedactor().redact(text)

    def detect(self, text: str) -> list[str]:
        detected: list[str] = []
        for entity, pattern, _ in REGEX_ENTITY_RULES:
            if pattern.search(text):
                detected.append(entity)
        return detected

    def redaction_report(self, text: str) -> dict:
        detected = self.detect(text)
        return {
            "redacted_text": self.redact(text),
            "entities_detected": detected,
            "backend": self.backend(),
        }


pii_service = PIIRedactionService()
