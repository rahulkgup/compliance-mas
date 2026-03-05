"""Unit tests for PII scanner."""

import pytest

from compliancemas.compliance.pii import PIIScanner, PIIType

# , PIIMatch,


class TestPIIScanner:
    """Test the PII Scanner."""

    @pytest.fixture
    def scanner(self):
        """Create a PII scanner for testing."""
        return PIIScanner()

    def test_scanner_created(self, scanner):
        """Test scanner can be created."""
        assert scanner is not None
        assert hasattr(scanner, "scan")

    # SSN Tests
    def test_scan_ssn_basic(self, scanner):
        """Test scanning for basic SSN format."""
        text = "Patient SSN is 123-45-6789"
        matches = scanner.scan(text)
        assert len(matches) == 1
        assert matches[0].pii_type == PIIType.SSN
        assert matches[0].type == "SSN"
        assert matches[0].matched_text == "123-45-6789"

    def test_scan_multiple_ssn(self, scanner):
        """Test scanning for multiple SSN."""
        text = "First SSN: 111-22-3333 and second: 999-88-7777"
        matches = scanner.scan(text)
        assert len(matches) == 2
        assert all(m.type == "SSN" for m in matches)

    def test_scan_ssn_no_false_positives(self, scanner):
        """Test that number sequences are not false positives for SSN."""
        text = "The code is 123 and then 45 and finally 6789"
        matches = scanner.scan(text)
        ssn_matches = [m for m in matches if m.type == "SSN"]
        assert len(ssn_matches) == 0

    # Email Tests
    def test_scan_email_basic(self, scanner):
        """Test scanning for basic email."""
        text = "Contact: john@example.com for more info"
        matches = scanner.scan(text)
        email_matches = [m for m in matches if m.type == "EMAIL"]
        assert len(email_matches) == 1
        assert email_matches[0].matched_text == "john@example.com"

    def test_scan_multiple_emails(self, scanner):
        """Test scanning for multiple emails."""
        text = "Emails: alice@company.com and bob@other.org"
        matches = scanner.scan(text)
        email_matches = [m for m in matches if m.type == "EMAIL"]
        assert len(email_matches) == 2

    def test_scan_email_complex(self, scanner):
        """Test scanning for complex email formats."""
        text = "admin.user+tag@sub.domain.co.uk"
        matches = scanner.scan(text)
        email_matches = [m for m in matches if m.type == "EMAIL"]
        assert len(email_matches) == 1

    def test_scan_email_no_false_positives(self, scanner):
        """Test that domains without emails are not false positives."""
        text = "Visit our website at example.com"
        matches = scanner.scan(text)
        email_matches = [m for m in matches if m.type == "EMAIL"]
        assert len(email_matches) == 0

    # Phone Tests
    def test_scan_phone_basic(self, scanner):
        """Test scanning for basic phone number."""
        text = "Call 123-456-7890 for support"
        matches = scanner.scan(text)
        phone_matches = [m for m in matches if m.type == "PHONE"]
        assert len(phone_matches) == 1

    def test_scan_phone_with_parens(self, scanner):
        """Test scanning for phone with parentheses."""
        text = "Phone: (555) 123-4567"
        matches = scanner.scan(text)
        phone_matches = [m for m in matches if m.type == "PHONE"]
        assert len(phone_matches) == 1

    def test_scan_phone_with_dots(self, scanner):
        """Test scanning for phone with dots."""
        text = "Number: 555.123.4567"
        matches = scanner.scan(text)
        phone_matches = [m for m in matches if m.type == "PHONE"]
        assert len(phone_matches) == 1

    def test_scan_phone_multiple_formats(self, scanner):
        """Test scanning for phone numbers in various formats."""
        text = "Call 555-123-4567 or (555) 123-4567 or 555.123.4567"
        matches = scanner.scan(text)
        phone_matches = [m for m in matches if m.type == "PHONE"]
        assert len(phone_matches) == 3

    def test_scan_phone_no_false_positives(self, scanner):
        """Test that number sequences are not false positives for phone."""
        text = "The value is 5 and then 55 and then 123"
        matches = scanner.scan(text)
        phone_matches = [m for m in matches if m.type == "PHONE"]
        assert len(phone_matches) == 0

    def test_scan_phone_with_country_code(self, scanner):
        """Test scanning for phone with country code."""
        text = "Call +1 555-123-4567 or +1 (555) 123-4567"
        matches = scanner.scan(text)
        phone_matches = [m for m in matches if m.type == "PHONE"]
        assert len(phone_matches) == 2

    # MRN Tests
    def test_scan_mrn_basic(self, scanner):
        """Test scanning for basic MRN."""
        text = "Patient MRN: 123456"
        matches = scanner.scan(text)
        mrn_matches = [m for m in matches if m.type == "MRN"]
        assert len(mrn_matches) == 1

    def test_scan_mrn_with_equals(self, scanner):
        """Test scanning for MRN with equals sign."""
        text = "MRN=987654"
        matches = scanner.scan(text)
        mrn_matches = [m for m in matches if m.type == "MRN"]
        assert len(mrn_matches) == 1

    def test_scan_mrn_long_number(self, scanner):
        """Test scanning for MRN with longer numbers."""
        text = "Medical Record Number 123456789"
        matches = scanner.scan(text)
        mrn_matches = [m for m in matches if m.type == "MRN"]
        assert len(mrn_matches) == 1

    def test_scan_mrn_case_insensitive(self, scanner):
        """Test that MRN scanning is case-insensitive."""
        text = "Patient mrn: 111222333"
        matches = scanner.scan(text)
        mrn_matches = [m for m in matches if m.type == "MRN"]
        assert len(mrn_matches) == 1

    # Negative Tests
    def test_negative_cases(self, scanner):
        """Test negative cases to avoid false positives."""
        negative_texts = [
            "Zip: 30096",
            "Date: 12-25-2025",
            "Order ORD-123-456",
            "Price: $123.45",
            "ID: 12345",
            "Amount 123456",
            "Code 123 45 67890",
            "Version 1.23.45",
            "Contact: (12) 345-6789",
            "Event at 12:34:56",
        ]
        for text in negative_texts:
            assert len(scanner.scan(text)) == 0, f"False positive found in: {text}"

    # Combined Tests
    def test_scan_mixed_pii(self, scanner):
        """Test scanning text with multiple types of PII."""
        text = """
        Patient: John Doe
        SSN: 123-45-6789
        Email: john@hospital.com
        Phone: (555) 123-4567
        MRN: 987654
        """
        matches = scanner.scan(text)
        assert len(matches) >= 4
        # types_found = set(m.type for m in matches)
        types_found = {m.type for m in matches}
        assert "SSN" in types_found
        assert "EMAIL" in types_found
        assert "PHONE" in types_found
        assert "MRN" in types_found

    def test_get_pii_types(self, scanner):
        """Test getting list of PII types found."""
        text = "SSN 123-45-6789 and email john@example.com"
        types = scanner.get_pii_types(text)
        assert len(types) == 2
        assert "SSN" in types
        assert "EMAIL" in types

    def test_get_pii_types_no_duplicates(self, scanner):
        """Test that get_pii_types returns unique types."""
        text = "First: 123-45-6789 and second: 987-65-4321"
        types = scanner.get_pii_types(text)
        assert types.count("SSN") == 1  # Only one "SSN" in list
        assert len(types) == 1

    def test_has_pii_true(self, scanner):
        """Test has_pii returns True when PII found."""
        text = "My SSN is 123-45-6789"
        assert scanner.has_pii(text) is True

    def test_has_pii_false(self, scanner):
        """Test has_pii returns False when no PII found."""
        text = "The quick brown fox jumps over the lazy dog"
        assert scanner.has_pii(text) is False

    def test_match_positions(self, scanner):
        """Test that match positions are correct."""
        text = "Email: john@example.com here"
        matches = scanner.scan(text)
        email_matches = [m for m in matches if m.type == "EMAIL"]
        assert len(email_matches) == 1
        match = email_matches[0]
        assert text[match.start_pos : match.end_pos] == "john@example.com"

    def test_empty_text(self, scanner):
        """Test scanning empty text."""
        matches = scanner.scan("")
        assert matches == []

    def test_whitespace_text(self, scanner):
        """Test scanning whitespace-only text."""
        matches = scanner.scan("   \n\t  ")
        assert matches == []

    def test_pii_match_type_property(self, scanner):
        """Test PIIMatch type property."""
        text = "SSN: 123-45-6789"
        matches = scanner.scan(text)
        ssn_match = [m for m in matches if m.pii_type == PIIType.SSN][0]
        assert ssn_match.type == "SSN"
        assert isinstance(ssn_match.type, str)

    def test_realistic_patient_record(self, scanner):
        """Test scanning a realistic patient record."""
        record = """
        PATIENT RECORD
        Name: Jane Smith
        DOB: 01/15/1985
        SSN: 456-78-9123
        MRN: 555666777
        Contact: (800) 555-0123
        Email: jane.smith@mail.com
        Insurance: Blue Cross
        """
        matches = scanner.scan(record)
        # types_found = set(m.type for m in matches)
        types_found = {m.type for m in matches}
        assert "SSN" in types_found
        assert "PHONE" in types_found
        assert "EMAIL" in types_found
        assert "MRN" in types_found
