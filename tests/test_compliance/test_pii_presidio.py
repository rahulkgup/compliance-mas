from compliancemas.compliance.pii import PIIScanner
from compliancemas.compliance.pii_presidio import PresidioPIIScanner


def test_presidio_matches_regex_baseline():
    regex_scanner = PIIScanner()
    presidio_scanner = PresidioPIIScanner()

    test_cases = [
        "Patient John Doe (SSN: 123-45-6789) was admitted.",
        "Please send the results to jane.doe@hospital.org.",
        "Emergency contact: (555) 123-4567.",
        "The patient's MRN is MRN: 987654.",
        "Combined: user@example.com and MRN=112233.",
    ]

    for text in test_cases:
        regex_matches = regex_scanner.scan(text)
        presidio_matches = presidio_scanner.scan(text)

        regex_types = {m.pii_type for m in regex_matches}
        presidio_types = {m.pii_type for m in presidio_matches}

        assert len(regex_types) > 0, f"Expected baseline regex to find PII in: {text}"
        assert regex_types.issubset(presidio_types), (
            f"Presidio missed some PII types! Text: '{text}'. "
            f"Regex caught: {regex_types}, Presidio caught: {presidio_types}"
        )


def test_presidio_has_pii():
    scanner = PresidioPIIScanner()
    assert scanner.has_pii("SSN: 123-45-6789") is True
    assert scanner.has_pii("Email: jane@hospital.org") is True
    assert scanner.has_pii("No PII here") is False
