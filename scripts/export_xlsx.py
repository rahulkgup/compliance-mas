"""Convert stratified_review_30.csv to a formatted Excel workbook."""

import csv
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

DOMAIN_COLORS = {
    "healthcare": "D6EAF8",
    "financial": "D5F5E3",
    "legal": "FAD7A0",
    "hr": "E8DAEF",
    "cross_domain": "FDFEFE",
}
HEADER_FILL = "2E86C1"

csv_path = Path("docs/stratified_review_30.csv")
xlsx_path = Path("docs/stratified_review_30.xlsx")

wb = Workbook()
ws = wb.active
ws.title = "Stratified Review"

with csv_path.open(encoding="utf-8") as f:
    rows = list(csv.DictReader(f))
    headers = list(rows[0].keys())

# Write header row
for col_idx, header in enumerate(headers, start=1):
    cell = ws.cell(row=1, column=col_idx, value=header.replace("_", " ").title())
    cell.font = Font(bold=True, color="FFFFFF")
    cell.fill = PatternFill("solid", fgColor=HEADER_FILL)
    cell.alignment = Alignment(horizontal="center", wrap_text=True)

# Write data rows
for row_idx, row in enumerate(rows, start=2):
    domain = row.get("domain", "")
    fill_color = DOMAIN_COLORS.get(domain, "FFFFFF")
    for col_idx, header in enumerate(headers, start=1):
        cell = ws.cell(row=row_idx, column=col_idx, value=row[header])
        cell.fill = PatternFill("solid", fgColor=fill_color)
        cell.alignment = Alignment(wrap_text=True, vertical="top")
        if row.get("adversarial") == "Yes":
            cell.font = Font(bold=True)

# Set column widths
col_widths = {
    "scenario_id": 12,
    "name": 45,
    "domain": 14,
    "category": 22,
    "failure_mode": 28,
    "regulations": 18,
    "num_agents": 10,
    "num_operations": 12,
    "expected_decisions": 28,
    "compliance_violations": 20,
    "adversarial": 10,
    "description": 55,
}
for col_idx, header in enumerate(headers, start=1):
    ws.column_dimensions[get_column_letter(col_idx)].width = col_widths.get(header, 15)

# Freeze header row
ws.freeze_panes = "A2"

# Auto-filter
ws.auto_filter.ref = ws.dimensions

wb.save(xlsx_path)
print(f"Saved: {xlsx_path}")
