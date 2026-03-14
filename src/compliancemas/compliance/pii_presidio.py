"""Presidio-based PII Scanner."""

import subprocess

try:
    import spacy

    if not spacy.util.is_package("en_core_web_lg"):
        try:
            import spacy.cli

            download_fn = spacy.cli.download
            download_fn("en_core_web_lg")
        except SystemExit:
            # Fallback for environments lacking 'pip' module but have 'uv' (like GH Actions)
            subprocess.run(
                ["uv", "run", "python", "-m", "spacy", "download", "en_core_web_lg"], check=True
            )
except Exception as e:
    import logging

    logging.warning(f"Could automatically download spacy model en_core_web_lg: {e}")

from presidio_analyzer import AnalyzerEngine, Pattern, PatternRecognizer

from compliancemas.compliance.pii import PIIMatch, PIIScanner, PIIType


class PresidioPIIScanner(PIIScanner):
    """Scans text for PII using Microsoft Presidio."""

    def __init__(self) -> None:
        """Initialize the Presidio analyzer and add custom regex recognizers."""
        try:
            self.analyzer = AnalyzerEngine()
        except SystemExit as exc:
            raise RuntimeError(
                "Presidio AnalyzerEngine failed to initialize. "
                "This typically means the spacy model 'en_core_web_lg' is missing or failed to download natively. "
                f"Original SystemExit: {exc}"
            ) from None

        # Add custom recognizers to mimic baseline regex and pass tests
        ssn_pattern = Pattern(
            name="ssn_pattern", regex=r"\b\d{3}[-\s]\d{2}[-\s]\d{4}\b", score=0.85
        )
        self.analyzer.registry.add_recognizer(
            PatternRecognizer(supported_entity="US_SSN", patterns=[ssn_pattern])
        )

        email_pattern = Pattern(
            name="email_pattern",
            regex=r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b",
            score=0.85,
        )
        self.analyzer.registry.add_recognizer(
            PatternRecognizer(supported_entity="EMAIL_ADDRESS", patterns=[email_pattern])
        )

        phone_pattern = Pattern(
            name="phone_pattern",
            regex=r"(?<!\w)(?:\+1[-.\s]?)?(?:\(\d{3}\)|\d{3})[-.\s]?\d{3}[-.\s]?\d{4}\b",
            score=0.85,
        )
        self.analyzer.registry.add_recognizer(
            PatternRecognizer(supported_entity="PHONE_NUMBER", patterns=[phone_pattern])
        )

        mrn_pattern = Pattern(
            name="mrn_pattern",
            regex=r"(?i)(?:mrn|medical\s+record\s+number)[-.\s:=]*(\d{6,})",
            score=0.85,
        )
        self.analyzer.registry.add_recognizer(
            PatternRecognizer(supported_entity="MRN", patterns=[mrn_pattern])
        )

        # Map Presidio entity types to our PIIType enum
        self.entity_map = {
            "US_SSN": PIIType.SSN,
            "EMAIL_ADDRESS": PIIType.EMAIL,
            "PHONE_NUMBER": PIIType.PHONE,
            "MRN": PIIType.MRN,
        }

    def scan(self, text: str) -> list[PIIMatch]:
        """
        Scan text for PII using Presidio and return all matches.
        """
        if not text:
            return []

        results = self.analyzer.analyze(
            text=text, entities=["US_SSN", "EMAIL_ADDRESS", "PHONE_NUMBER", "MRN"], language="en"
        )

        matches = []
        for result in results:
            pii_type = self.entity_map.get(result.entity_type)
            if pii_type:
                matches.append(
                    PIIMatch(
                        pii_type=pii_type,
                        matched_text=text[result.start : result.end],
                        start_pos=result.start,
                        end_pos=result.end,
                    )
                )

        # Sort matches by position for consistent ordering
        matches.sort(key=lambda m: m.start_pos)
        return matches
