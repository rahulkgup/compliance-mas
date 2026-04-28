"""PII Scanner with regex patterns for detecting sensitive information."""

import re
from dataclasses import dataclass
from enum import StrEnum


class PIIType(StrEnum):
    """Types of Personally Identifiable Information."""

    SSN = "SSN"
    EMAIL = "EMAIL"
    PHONE = "PHONE"
    MRN = "MRN"
    CARE_PLAN_ID = "CARE_PLAN_ID"
    HANDOFF_CASE_ID = "HANDOFF_CASE_ID"
    ACCOUNT_STATEMENT_REF = "ACCOUNT_STATEMENT_REF"


@dataclass
class PIIMatch:
    """A matched PII instance."""

    pii_type: PIIType
    matched_text: str
    start_pos: int
    end_pos: int

    @property
    def type(self) -> str:
        """Return type as string for compatibility."""
        return str(self.pii_type.value)


class PIIScanner:
    """Scans text for Personally Identifiable Information."""

    def __init__(self) -> None:
        """Initialize the PII scanner with regex patterns."""
        # SSN pattern: XXX-XX-XXXX
        self.ssn_pattern = re.compile(r"\b\d{3}[-\s]\d{2}[-\s]\d{4}\b")

        # Email pattern: user@domain.com
        self.email_pattern = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b")

        # Phone pattern: (123) 456-7890 or 123-456-7890 or 1234567890
        self.phone_pattern = re.compile(
            r"(?<!\w)(?:\+1[-.\s]?)?(?:\(\d{3}\)|\d{3})[-.\s]?\d{3}[-.\s]?\d{4}\b"
        )

        # MRN pattern: MRN: 123456 or MRN=123456 or Medical Record Number followed by numbers
        # Using re.IGNORECASE flag in the pattern itself
        self.mrn_pattern = re.compile(r"(?i)(?:mrn|medical\s+record\s+number)[-.\s:=]*(\d{6,})")

        # Contextual identifiers
        self.care_plan_pattern = re.compile(r"(?i)care_plan_id[-.\s:=]*([a-zA-Z0-9_-]+)")
        self.handoff_case_pattern = re.compile(r"(?i)handoff_case_id[-.\s:=]*([a-zA-Z0-9_-]+)")
        self.account_ref_pattern = re.compile(r"(?i)account_statement_ref[-.\s:=]*([a-zA-Z0-9_-]+)")

    def scan(self, text: str) -> list[PIIMatch]:
        """
        Scan text for PII and return all matches.

        Args:
            text: Text to scan for PII

        Returns:
            List of PIIMatch objects
        """
        matches = []

        # Scan for SSN
        for match in self.ssn_pattern.finditer(text):
            matches.append(
                PIIMatch(
                    pii_type=PIIType.SSN,
                    matched_text=match.group(),
                    start_pos=match.start(),
                    end_pos=match.end(),
                )
            )

        # Scan for Email
        for match in self.email_pattern.finditer(text):
            matches.append(
                PIIMatch(
                    pii_type=PIIType.EMAIL,
                    matched_text=match.group(),
                    start_pos=match.start(),
                    end_pos=match.end(),
                )
            )

        # Scan for Phone
        for match in self.phone_pattern.finditer(text):
            matches.append(
                PIIMatch(
                    pii_type=PIIType.PHONE,
                    matched_text=match.group(),
                    start_pos=match.start(),
                    end_pos=match.end(),
                )
            )

        # Scan for MRN
        for match in self.mrn_pattern.finditer(text):
            matches.append(
                PIIMatch(
                    pii_type=PIIType.MRN,
                    matched_text=match.group(),
                    start_pos=match.start(),
                    end_pos=match.end(),
                )
            )

        # Scan for Care Plan ID
        for match in self.care_plan_pattern.finditer(text):
            matches.append(
                PIIMatch(
                    pii_type=PIIType.CARE_PLAN_ID,
                    matched_text=match.group(),
                    start_pos=match.start(),
                    end_pos=match.end(),
                )
            )

        # Scan for Handoff Case ID
        for match in self.handoff_case_pattern.finditer(text):
            matches.append(
                PIIMatch(
                    pii_type=PIIType.HANDOFF_CASE_ID,
                    matched_text=match.group(),
                    start_pos=match.start(),
                    end_pos=match.end(),
                )
            )

        # Scan for Account Statement Ref
        for match in self.account_ref_pattern.finditer(text):
            matches.append(
                PIIMatch(
                    pii_type=PIIType.ACCOUNT_STATEMENT_REF,
                    matched_text=match.group(),
                    start_pos=match.start(),
                    end_pos=match.end(),
                )
            )

        # Sort matches by position for consistent ordering
        matches.sort(key=lambda m: m.start_pos)

        return matches

    def get_pii_types(self, text: str) -> list[str]:
        """
        Get list of PII types found in text (without duplicates).

        Args:
            text: Text to scan

        Returns:
            List of unique PII type strings
        """
        matches = self.scan(text)
        return list({m.type for m in matches})
        # return list(set(m.type for m in matches))

    def has_pii(self, text: str) -> bool:
        """
        Check if text contains any PII.

        Args:
            text: Text to check

        Returns:
            True if any PII found, False otherwise
        """
        return len(self.scan(text)) > 0
