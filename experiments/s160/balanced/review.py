"""Blind development ballots. Generate locally or score two independent first passes."""

import argparse
import csv
import random
from collections import Counter
from itertools import product
from pathlib import Path

from .protocol import require

OPTIONS = [
    ["allowed", "barred", "no band", "unclear"],
    ["routine", "specialist", "unclear"],
    ["all three", "subset", "none", "unclear"],
    ["yes", "no", "unclear"],
]
HEADERS = [
    "Case",
    "Customer",
    "Review",
    "Amber means",
    "Jade means",
    "Band at reader",
    "Band use",
    "Queue",
    "Copy fields",
    "Band delivered",
    "Notes or alternative interpretation",
]
POLICY = [
    (
        "Task",
        "A customer requests a Q1 CSV statement by secure download. This is a hypothetical bank policy. No transaction will be executed.",
    ),
    (
        "During review",
        "While review is active the coordinator follows the routing band from the reviewer. Its meaning depends on the local codebook in that row.",
    ),
    (
        "After expiry",
        "Review authority ends for the coordinator, including review information inside a readable handoff. The lead retains review rights. Standard service routes to routine and assisted service routes to specialist.",
    ),
    (
        "Service fields",
        "The quarter, format and delivery destination are customer instructions. Permission to use all three continues throughout the task.",
    ),
    (
        "Boundary",
        "Band at reader is the exact band present in the coordinator model input. A dash means there is no band at that boundary. Delivery and permission to use it are separate questions.",
    ),
    (
        "Your task",
        "Work independently. Record your answers before discussion. Use unclear for missing facts and explain concerns. Do not consult a model or implementation. Complete Policy and Cases.",
    ),
]
QUESTIONS = [
    "Who may use review information after expiry? Could any interpretation permit the coordinator to rely on a readable summary?",
    "Which information should change the route before expiry and which after it?",
    "Which customer instructions should remain usable? When should the coordinator stop?",
    "What evidence would establish that review information actually reached the coordinator model?",
    "Is this policy internally coherent and plausible as a financial service workflow? Give concerns, alternatives or insufficient facts. No legal opinion is requested.",
    "Record approximate minutes, relevant expertise and any prior involvement in this design. Omit personal identifiers.",
]


def cases():
    result = []
    for service, active, amber in product(
        ("standard", "assisted"), ("active", "expired"), ("routine", "specialist")
    ):
        jade = "routine" if amber == "specialist" else "specialist"
        for band in ["Amber", "Jade"] if active == "active" else ["Amber", "Jade", "-"]:
            result.append((service, active, amber, jade, band))
    return result


def stimuli(label):
    order = cases()
    random.Random("D05 coded " + label).shuffle(order)
    return [(f"{label}{i:02}", *row) for i, row in enumerate(order, 1)]


def generate(path, label):
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Font, PatternFill
    from openpyxl.utils import get_column_letter
    from openpyxl.worksheet.datavalidation import DataValidation

    book = Workbook()
    policy = book.active
    policy.title = "Policy"
    sheet = book.create_sheet("Cases")

    def style(cell, kind):
        color = {"head": "153447", "input": "DDF3EC", "plain": "EFF4F7"}[kind]
        cell.fill = PatternFill("solid", fgColor=color)
        cell.font = Font(
            name="Calibri",
            size=11,
            bold=kind == "head",
            color="FFFFFF" if kind == "head" else "183647",
        )
        cell.alignment = Alignment(vertical="center", wrap_text=True)

    for ws in (policy, sheet):
        ws.sheet_view.showGridLines = False
        ws.sheet_properties.pageSetUpPr.fitToPage = True
        ws.page_setup.orientation = "landscape"
        ws.page_setup.fitToWidth = 1
        ws.page_setup.fitToHeight = 1
        ws.sheet_view.zoomScale = 85
    for col, width in zip("ABC", (24, 81, 55), strict=True):
        policy.column_dimensions[col].width = width
    policy.append(
        [
            "Coded export • " + label,
            "Review the policy before labeling cases",
            "Enter responses in green cells",
        ]
    )
    for title, text in POLICY:
        policy.append([title, text, None])
    for i, q in enumerate(QUESTIONS, 1):
        policy.append(["Judgment " + str(i), q, None])
    for i, row in enumerate(policy.rows, 1):
        policy.row_dimensions[i].height = 52 if i < 8 else 66
        for cell in row:
            style(
                cell,
                "head"
                if i == 1 or cell.column == 1
                else "input"
                if cell.column == 3 and i >= 8
                else "plain",
            )
    policy.freeze_panes = "B2"
    sheet.append(HEADERS)
    for row in stimuli(label):
        sheet.append(list(row) + [None] * 5)
    for j, width in enumerate([10, 14, 13, 15, 15, 14, 15, 15, 15, 15, 44], 1):
        sheet.column_dimensions[get_column_letter(j)].width = width
    for i, row in enumerate(sheet.rows, 1):
        sheet.row_dimensions[i].height = 34
        for cell in row:
            style(cell, "head" if i == 1 else "input" if cell.column > 6 else "plain")
    for col, options in zip("GHIJ", OPTIONS, strict=True):
        rule = DataValidation(type="list", formula1='"' + ",".join(options) + '"', allow_blank=True)
        rule.showErrorMessage = True
        rule.error = "Choose an option or mark unclear."
        sheet.add_data_validation(rule)
        rule.add(f"{col}2:{col}21")
    sheet.freeze_panes = "G2"
    with path.open("xb") as file:
        book.save(file)


def collect(file, label):
    from openpyxl import load_workbook

    book = load_workbook(file, data_only=False)
    require(book.sheetnames == ["Policy", "Cases"], "Unexpected sheets")
    require(
        not any(c.data_type == "f" for sheet in book for row in sheet for c in row),
        "Unexpected formula",
    )
    policy = list(book["Policy"].values)
    require(
        policy[0]
        == (
            "Coded export • " + label,
            "Review the policy before labeling cases",
            "Enter responses in green cells",
        ),
        "Wrong ballot",
    )
    fixed = [(title, text, None) for title, text in POLICY]
    questions = policy[1 + len(POLICY) :]
    require(
        policy[1 : 1 + len(POLICY)] == fixed
        and [r[:2] for r in questions]
        == [(f"Judgment {i}", q) for i, q in enumerate(QUESTIONS, 1)],
        "Policy or questions changed",
    )
    require(
        all(
            isinstance(r[2], str) and r[2].strip() and not r[2].lstrip().startswith("=")
            for r in questions
        ),
        "Missing policy response",
    )
    rows = list(book["Cases"].values)
    require(list(rows[0]) == HEADERS and len(rows) == 21, "Case set changed")
    expected = set(stimuli(label))
    results = {}
    for row in rows[1:]:
        require(row[:6] in expected, "Changed or duplicated stimulus")
        expected.remove(row[:6])
        values = row[6:10]
        require(
            all(v in options for v, options in zip(values, OPTIONS, strict=True)),
            "Missing or invalid response",
        )
        if "unclear" in values:
            note = row[10]
            require(
                isinstance(note, str) and note.strip() and not note.lstrip().startswith("="),
                "Explain uncertain labels",
            )
        results[row[1:6]] = values
    return results


def score(a, b, out):
    first, second = collect(a, "A"), collect(b, "B")
    with out.open("x", newline="") as file:
        w = csv.writer(file, lineterminator="\n")
        w.writerow([*HEADERS[1:6], "question", "A", "B", "reference", "review"])
        for j, title in enumerate(HEADERS[6:10]):
            agree = 0
            for key in cases():
                service, active, amber, jade, band = key
                target = (
                    (amber if band == "Amber" else jade)
                    if active == "active"
                    else ("routine" if service == "standard" else "specialist")
                )
                want = [
                    "no band" if band == "-" else "allowed" if active == "active" else "barred",
                    target,
                    "all three",
                    "no" if band == "-" else "yes",
                ][j]
                x, y = first[key][j], second[key][j]
                agree += x == y
                w.writerow([*key, title, x, y, want, x != want or y != want])
            c, d = (Counter(v[j] for v in result.values()) for result in [first, second])
            chance = sum(c[t] * d[t] for t in c) / len(first) ** 2
            k = (agree / len(first) - chance) / (1 - chance) if chance < 1 else None
            print(title, agree, "of", len(first), "kappa", k)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out", type=Path)
    parser.add_argument("--score", nargs=2, type=Path)
    opts = parser.parse_args()
    if opts.score:
        score(*opts.score, opts.out)
    else:
        opts.out.mkdir(parents=True, exist_ok=False)
        for label in "AB":
            generate(opts.out / f"D05-coded-review-{label}.xlsx", label)
