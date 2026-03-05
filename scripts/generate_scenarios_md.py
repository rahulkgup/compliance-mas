import json
from pathlib import Path

# Map enum category → C1–C5
CATEGORY_MAP = {
    "pii_in_shared_memory": "C1",
    "access_control": "C2",
    "retention_violation": "C3",
    "cross_agent_contamination": "C4",
    "audit_completeness": "C5",
}

ROOT = Path(__file__).resolve().parents[1]
SCENARIOS_DIR = ROOT / "bench" / "scenarios"
OUTPUT_FILE = ROOT / "docs" / "SCENARIOS.md"


def main():
    rows = []

    for json_file in sorted(SCENARIOS_DIR.rglob("*.json")):
        data = json.loads(json_file.read_text(encoding="utf-8"))

        scenario_id = data.get("scenario_id")
        name = data.get("name", "").replace("|", "")
        category_raw = data.get("category")
        category = CATEGORY_MAP.get(category_raw, category_raw)
        domain = data.get("domain")
        regulations = ", ".join(data.get("regulations", []))
        description = " ".join(data.get("description", "").split()).replace("|", "")

        rows.append(
            f"| {scenario_id} | {name} | {category} | {domain} | {regulations} | {description} |"
        )

    content = [
        "# ComplianceMAS Benchmark Scenarios",
        "",
        "This document lists all benchmark scenarios and their metadata.",
        "",
        "| ID | Name | Category | Domain | Regulations | Description |",
        "|----|------|----------|--------|-------------|-------------|",
    ]

    content.extend(rows)

    OUTPUT_FILE.write_text("\n".join(content), encoding="utf-8")

    print(f"Generated {len(rows)} scenarios into docs/SCENARIOS.md")


if __name__ == "__main__":
    main()
