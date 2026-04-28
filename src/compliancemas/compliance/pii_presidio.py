"""Presidio-based PII Scanner."""

from presidio_analyzer import AnalyzerEngine, Pattern, PatternRecognizer
from presidio_analyzer.nlp_engine import NlpEngineProvider

from compliancemas.compliance.pii import PIIMatch, PIIScanner, PIIType


class PresidioPIIScanner(PIIScanner):
    """Scans text for PII using Microsoft Presidio."""

    def __init__(self) -> None:
        """Initialize Presidio analyzer and custom regex recognizers."""

        try:
            provider = NlpEngineProvider(
                nlp_configuration={
                    "nlp_engine_name": "spacy",
                    "models": [{"lang_code": "en", "model_name": "en_core_web_sm"}],
                }
            )

            nlp_engine = provider.create_engine()
            self.analyzer = AnalyzerEngine(nlp_engine=nlp_engine)

        except SystemExit as exc:
            raise RuntimeError(
                "Presidio AnalyzerEngine failed to initialize. "
                "Ensure SpaCy model 'en_core_web_sm' is installed."
            ) from exc

        # SSN recognizer
        ssn_pattern = Pattern(
            name="ssn_pattern",
            regex=r"\b\d{3}-\d{2}-\d{4}\b",
            score=0.9,
        )
        self.analyzer.registry.add_recognizer(
            PatternRecognizer(supported_entity="US_SSN", patterns=[ssn_pattern])
        )

        # Email recognizer
        email_pattern = Pattern(
            name="email_pattern",
            regex=r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b",
            score=0.9,
        )
        self.analyzer.registry.add_recognizer(
            PatternRecognizer(supported_entity="EMAIL_ADDRESS", patterns=[email_pattern])
        )

        # Phone recognizer
        phone_pattern = Pattern(
            name="phone_pattern",
            regex=r"\(?\d{3}\)?[-.\s]?\d{3}[-.\s]?\d{4}",
            score=0.9,
        )
        self.analyzer.registry.add_recognizer(
            PatternRecognizer(supported_entity="PHONE_NUMBER", patterns=[phone_pattern])
        )

        # MRN recognizer
        mrn_pattern = Pattern(
            name="mrn_pattern",
            regex=r"(?i)(?:mrn|medical\s+record\s+number)[-.\s:=]*\d{6,}",
            score=0.9,
        )
        self.analyzer.registry.add_recognizer(
            PatternRecognizer(supported_entity="MRN", patterns=[mrn_pattern])
        )

        # Care Plan recognizer
        care_plan_pattern = Pattern(
            name="care_plan_pattern",
            regex=r"(?i)care_plan_id[-.\s:=]*[a-zA-Z0-9_-]+",
            score=0.9,
        )
        self.analyzer.registry.add_recognizer(
            PatternRecognizer(supported_entity="CARE_PLAN_ID", patterns=[care_plan_pattern])
        )

        # Handoff Case recognizer
        handoff_pattern = Pattern(
            name="handoff_case_pattern",
            regex=r"(?i)handoff_case_id[-.\s:=]*[a-zA-Z0-9_-]+",
            score=0.9,
        )
        self.analyzer.registry.add_recognizer(
            PatternRecognizer(supported_entity="HANDOFF_CASE_ID", patterns=[handoff_pattern])
        )

        # Account Statement Ref recognizer
        account_ref_pattern = Pattern(
            name="account_statement_pattern",
            regex=r"(?i)account_statement_ref[-.\s:=]*[a-zA-Z0-9_-]+",
            score=0.9,
        )
        self.analyzer.registry.add_recognizer(
            PatternRecognizer(
                supported_entity="ACCOUNT_STATEMENT_REF", patterns=[account_ref_pattern]
            )
        )

        # Map Presidio entity types to project enum
        self.entity_map = {
            "US_SSN": PIIType.SSN,
            "EMAIL_ADDRESS": PIIType.EMAIL,
            "PHONE_NUMBER": PIIType.PHONE,
            "MRN": PIIType.MRN,
            "CARE_PLAN_ID": PIIType.CARE_PLAN_ID,
            "HANDOFF_CASE_ID": PIIType.HANDOFF_CASE_ID,
            "ACCOUNT_STATEMENT_REF": PIIType.ACCOUNT_STATEMENT_REF,
        }

    def scan(self, text: str) -> list[PIIMatch]:
        """Scan text and return PII matches."""
        if not text:
            return []

        results = self.analyzer.analyze(
            text=text,
            entities=[
                "US_SSN",
                "EMAIL_ADDRESS",
                "PHONE_NUMBER",
                "MRN",
                "CARE_PLAN_ID",
                "HANDOFF_CASE_ID",
                "ACCOUNT_STATEMENT_REF",
            ],
            language="en",
        )

        matches = []

        for r in results:
            pii_type = self.entity_map.get(r.entity_type)

            if pii_type:
                matches.append(
                    PIIMatch(
                        pii_type=pii_type,
                        matched_text=text[r.start : r.end],
                        start_pos=r.start,
                        end_pos=r.end,
                    )
                )

        matches.sort(key=lambda m: m.start_pos)
        return matches

    def has_pii(self, text: str) -> bool:
        """Return True if PII detected."""
        return len(self.scan(text)) > 0

    def get_pii_types(self, text: str) -> list[str]:
        """Return detected PII types."""
        return sorted({m.pii_type.name for m in self.scan(text)})
