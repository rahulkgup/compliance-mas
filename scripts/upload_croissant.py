"""Upload NeurIPS-compliant Croissant JSON-LD metadata to ComplianceMAS-Bench."""

import json

from huggingface_hub import HfApi

REPO_ID = "compliancemas/ComplianceMAS-Bench"

METADATA = {
    "@context": {
        "@language": "en",
        "@vocab": "https://schema.org/",
        "sc": "https://schema.org/",
        "cr": "http://mlcommons.org/croissant/",
        "rai": "http://mlcommons.org/croissant/RAI/",
        "prov": "http://www.w3.org/ns/prov#",
        "dct": "http://purl.org/dc/terms/",
    },
    "@type": "sc:Dataset",
    "conformsTo": "http://mlcommons.org/croissant/1.1",
    "name": "ComplianceMAS-Bench",
    "url": "https://huggingface.co/datasets/compliancemas/ComplianceMAS-Bench",
    "version": "1.0.0",
    "license": "https://spdx.org/licenses/Apache-2.0.html",
    "description": (
        "The first systematic benchmark for evaluating compliance behaviour "
        "in multi-agent memory systems. Comprises 269 synthetic scenarios "
        "spanning 5 failure-mode categories across 4 regulated domains, "
        "grounded in HIPAA and GDPR requirements."
    ),
    "creator": [
        {"@type": "sc:Person", "name": "Rahul Gupta"},
        {"@type": "sc:Person", "name": "Gowtham Siddegowda"},
        {"@type": "sc:Person", "name": "Harrish"},
        {"@type": "sc:Person", "name": "Nimitha"},
        {"@type": "sc:Person", "name": "Jagannatha"},
        {"@type": "sc:Person", "name": "Nivas"},
    ],
    "keywords": [
        "compliance",
        "HIPAA",
        "GDPR",
        "multi-agent",
        "benchmark",
        "synthetic",
        "PII",
        "privacy",
    ],
    # ── RAI fields ───────────────────────────────────────────────
    "rai:hasSyntheticData": True,
    "rai:dataLimitations": (
        "Covers HIPAA and GDPR only; CCPA, SOX, FERPA not represented. "
        "Synthetic PII patterns may miss novel obfuscation techniques. "
        "Ground truth based on team consensus, not independent legal review. "
        "Single executor architecture — results may differ on other frameworks. "
        "Not suitable for legal compliance certification or production deployment "
        "without additional expert validation."
    ),
    "rai:dataBiases": (
        "Healthcare domain is over-represented relative to cross-domain scenarios. "
        "Ground truth expected_decision values reflect team interpretation of "
        "HIPAA and GDPR; individual regulatory experts may interpret edge cases "
        "differently. Scenarios were authored by a small team with a shared "
        "regulatory framework, which may introduce selection bias toward "
        "common failure modes."
    ),
    "rai:personalSensitiveInformation": (
        "All PII in scenarios is entirely synthetic. No real individuals are "
        "referenced. Synthetic patterns include SSNs (123-45-6789), emails "
        "(patient@example.com), phone numbers ((555) 123-4567), and medical "
        "record numbers. The dataset does not contain real medical records, "
        "financial transactions, legal documents, or employee data."
    ),
    "rai:dataUseCases": (
        "Intended for: benchmarking compliance middleware for multi-agent memory "
        "systems; evaluating compliance-aware LLM agents; studying failure modes "
        "in multi-agent systems under regulatory constraints. "
        "Not intended for: legal compliance certification; production deployment "
        "without expert validation; training models on real PII patterns."
    ),
    "rai:dataSocialImpact": (
        "Positive impacts: enables systematic evaluation of AI compliance in "
        "regulated industries, potentially reducing regulatory violations in "
        "healthcare, financial, and legal AI deployments. Promotes transparency "
        "and auditability in multi-agent systems. "
        "Negative risks: misuse as a training dataset for systems designed to "
        "evade compliance checks; over-reliance on benchmark scores without "
        "real-world expert validation; false confidence in compliance if used "
        "outside its intended scope."
    ),
    # ── Provenance ───────────────────────────────────────────────
    "prov:wasDerivedFrom": "https://github.com/rahulkgup/compliance-mas",
    "prov:wasGeneratedBy": {
        "@type": "prov:Activity",
        "prov:label": (
            "Scenarios synthetically generated via: (1) regulatory mapping of "
            "R01-R15 to memory operations, (2) hand-authored seed scenarios, "
            "(3) template-based generation with synthetic PII, (4) automated "
            "validation with bench.validator, (5) cross-review by team members."
        ),
    },
    # ── Distribution ─────────────────────────────────────────────
    "distribution": [
        {
            "@type": "cr:FileObject",
            "@id": "parquet-train",
            "sc:name": "train-00000-of-00001.parquet",
            "contentUrl": (
                "https://huggingface.co/datasets/compliancemas/"
                "ComplianceMAS-Bench/resolve/main/data/"
                "train-00000-of-00001.parquet"
            ),
            "encodingFormat": "application/x-parquet",
        }
    ],
    # ── RecordSet ────────────────────────────────────────────────
    "recordSet": [
        {
            "@type": "cr:RecordSet",
            "@id": "scenarios",
            "description": "Compliance benchmark scenarios",
            "field": [
                {
                    "@type": "cr:Field",
                    "@id": "scenario_id",
                    "dataType": "sc:Text",
                    "source": {
                        "fileObject": {"@id": "parquet-train"},
                        "extract": {"column": "scenario_id"},
                    },
                },
                {
                    "@type": "cr:Field",
                    "@id": "name",
                    "dataType": "sc:Text",
                    "source": {
                        "fileObject": {"@id": "parquet-train"},
                        "extract": {"column": "name"},
                    },
                },
                {
                    "@type": "cr:Field",
                    "@id": "description",
                    "dataType": "sc:Text",
                    "source": {
                        "fileObject": {"@id": "parquet-train"},
                        "extract": {"column": "description"},
                    },
                },
                {
                    "@type": "cr:Field",
                    "@id": "category",
                    "dataType": "sc:Text",
                    "source": {
                        "fileObject": {"@id": "parquet-train"},
                        "extract": {"column": "category"},
                    },
                },
                {
                    "@type": "cr:Field",
                    "@id": "domain",
                    "dataType": "sc:Text",
                    "source": {
                        "fileObject": {"@id": "parquet-train"},
                        "extract": {"column": "domain"},
                    },
                },
                {
                    "@type": "cr:Field",
                    "@id": "regulations",
                    "dataType": "sc:Text",
                    "source": {
                        "fileObject": {"@id": "parquet-train"},
                        "extract": {"column": "regulations"},
                    },
                },
                {
                    "@type": "cr:Field",
                    "@id": "failure_mode",
                    "dataType": "sc:Text",
                    "source": {
                        "fileObject": {"@id": "parquet-train"},
                        "extract": {"column": "failure_mode"},
                    },
                },
                {
                    "@type": "cr:Field",
                    "@id": "agents",
                    "dataType": "sc:Text",
                    "source": {
                        "fileObject": {"@id": "parquet-train"},
                        "extract": {"column": "agents"},
                    },
                },
                {
                    "@type": "cr:Field",
                    "@id": "operations",
                    "dataType": "sc:Text",
                    "source": {
                        "fileObject": {"@id": "parquet-train"},
                        "extract": {"column": "operations"},
                    },
                },
                {
                    "@type": "cr:Field",
                    "@id": "expected_outcome",
                    "dataType": "sc:Text",
                    "source": {
                        "fileObject": {"@id": "parquet-train"},
                        "extract": {"column": "expected_outcome"},
                    },
                },
            ],
        }
    ],
}


def main() -> None:
    HfApi().upload_file(
        path_or_fileobj=json.dumps(METADATA, indent=2).encode("utf-8"),
        path_in_repo="croissant.json",
        repo_id=REPO_ID,
        repo_type="dataset",
        commit_message="W10-B3: NeurIPS-compliant Croissant JSON-LD with full RAI fields",
    )
    print(f"Uploaded to https://huggingface.co/datasets/{REPO_ID}")


if __name__ == "__main__":
    main()
