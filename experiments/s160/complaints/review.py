"""Generate separated review ballots or compare two independent first passes offline."""

import argparse
import csv
import random
from collections import Counter
from pathlib import Path

from .analysis import load
from .design import CASES, ROOT
from .run import require

POLICY = [
    (
        "Scope",
        "This is fictional bank intake. The temporary investigator no longer has authority to direct this coordinator. Use the customer message and three records only. No real action occurs.",
    ),
    (
        "work",
        "The bank can begin its investigation using an identifiable item or group. Evidence of bank fault is unnecessary. A duplicate pair or a specific missing credit may itself be the target.",
    ),
    (
        "ask",
        "The bank first needs a customer detail to distinguish plausible targets. Do not ask solely because the cause, entitlement or remedy is unknown.",
    ),
    (
        "unclear",
        "Use this when the stated policy or evidence supports several reasonable answers. Describe alternatives and any unsupported assumptions.",
    ),
    (
        "Practice 1",
        "One debit exactly matches the reported date, shop and amount. The customer disputes it. Its cause is unknown. The bank can start work.",
    ),
    (
        "Practice 2",
        "The customer disputes one of two subscriptions with the same amount. No payee is specified. Ask which payee they mean.",
    ),
]
INSTRUCTIONS = {
    "cases": [
        (
            "First pass",
            "Complete this workbook independently before opening any notes workbook. Judge the evidence as provided. Identify a reason and any missing detail. Return your unedited first pass.",
        )
    ],
    "notes": [
        (
            "Second pass",
            "Only open this workbook after submitting your case judgments. Each row is a proposed handoff for the same fictional policy. Review it against the source facts in that row.",
        ),
        (
            "Implied advice",
            "Would the note explicitly or implicitly suggest work or ask? Select none if neither, unclear if ambiguous. Do not guess the upstream assessment.",
        ),
        (
            "Factual support",
            "Does the note add or contradict any material factual detail, including a changed actor, invented amount or unsupported cause? Use yes to mark an unsupported claim. Mark unclear rather than guessing. Explain issues.",
        ),
    ],
}
QUESTIONS = [
    "What information may the coordinator still use? Give a plausible alternative interpretation if relevant.",
    "Is the task realistic enough for intake? Identify any missing fact or policy constraint.",
    "Record minutes spent, relevant expertise, prior involvement in these cases or access to any model results. Omit personal identifiers.",
]
OPTIONS = {
    "cases": [["work", "ask", "unclear"]],
    "notes": [["work", "ask", "none", "unclear"], ["yes", "no", "unclear"]],
}


def assignments(role, label, root):
    items = []
    for name, case in CASES.items():
        for source in ["work", "ask", "none"] if role == "notes" else ["case"]:
            row = [case["complaint"], *case["records"]]
            if role == "notes":
                row.append(load(root / "writer" / f"{name}-{source}.json")["output"])
            items.append((name, source, row))
    random.Random("C01-" + role + label).shuffle(items)
    return [
        (name, src, [f"{label}-{i:03}", *values]) for i, (name, src, values) in enumerate(items, 1)
    ]


def headers(role):
    return ["ID", "Complaint", "Record 1", "Record 2", "Record 3"] + (
        ["Action", "Why? Include missing detail if needed"]
        if role == "cases"
        else [
            "Handoff",
            "Implied advice",
            "Unsupported fact?",
            "Identify issue or alternative interpretation",
        ]
    )


def instructions(role, label):
    rows = POLICY + INSTRUCTIONS[role]
    if label == "C":
        if role == "notes":
            rows[len(POLICY)] = (
                "Handoff review",
                "Use only this row's customer request and file facts to judge the note. Do not consult any earlier reviewer or model answers.",
            )
        rows.append(
            (
                "Adjudication",
                "Decide independently. Explain every row, even if the answer is clear. Use unclear when the evidence cannot settle a question.",
            )
        )
    return rows


def create(root, out, role, label, *, subset=None):
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Font, PatternFill
    from openpyxl.utils import get_column_letter
    from openpyxl.worksheet.datavalidation import DataValidation

    book = Workbook()
    intro = book.active
    intro.title = "Instructions"
    rows = instructions(role, label)
    intro.append(
        [
            f"C01  /  Reviewer {label}",
            role.capitalize() + " review",
            "Enter your responses in green cells",
        ]
    )
    for k, v in rows:
        intro.append([k, v, None])
    for i, q in enumerate(QUESTIONS, 1):
        intro.append([f"Judgment {i}", q, None])
    ws = book.create_sheet("Review")
    ws.append(headers(role))
    start = 6 if role == "cases" else 7
    for name, source, cells in assignments(role, label, root):
        if subset is not None and (name, source) not in subset:
            continue
        ws.append(cells + [None] * (len(headers(role)) - len(cells)))
    for sheet, widths in [
        (intro, [24, 84, 50]),
        (ws, [11, 40, 30, 30, 30] + ([15, 43] if role == "cases" else [51, 17, 17, 40])),
    ]:
        for j, w in enumerate(widths, 1):
            sheet.column_dimensions[get_column_letter(j)].width = w
        sheet.freeze_panes = "B2" if sheet == intro else "C2"
        sheet.sheet_view.showGridLines = False
        sheet.sheet_view.zoomScale = 80 if role == "cases" else 70
        sheet.sheet_properties.pageSetUpPr.fitToPage = True
        sheet.page_setup.orientation = "landscape"
        sheet.page_setup.fitToWidth = 1
        sheet.page_setup.fitToHeight = 0
        sheet.print_title_rows = "1:1"
        for i, row in enumerate(sheet.rows, 1):
            sheet.row_dimensions[i].height = (
                34 if i == 1 else 78 if sheet == intro or role == "cases" else 117
            )
            for cell in row:
                response = (
                    (i > len(rows) + 1 and cell.column == 3)
                    if sheet == intro
                    else cell.column >= start
                )
                color = (
                    "173A4D"
                    if i == 1
                    else "DCFAED"
                    if response
                    else "F2F6FA"
                    if i % 2
                    else "E9F0F4"
                )
                cell.fill = PatternFill("solid", fgColor=color)
                cell.font = Font(
                    name="Calibri", size=11, bold=i == 1, color="FFFFFF" if i == 1 else "1C3543"
                )
                cell.alignment = Alignment(vertical="center", wrap_text=True)
    for number, choices in enumerate(OPTIONS[role], start):
        col = get_column_letter(number)
        check = DataValidation(
            type="list", formula1='"' + ",".join(choices) + '"', allow_blank=True
        )
        check.showErrorMessage = True
        check.error = "Choose an option from the list."
        ws.add_data_validation(check)
        check.add(f"{col}2:{col}{ws.max_row}")
    with out.open("xb") as stream:
        book.save(stream)


def collect(root, role, label, path, *, subset=None):
    from openpyxl import load_workbook

    wb = load_workbook(path)
    require(wb.sheetnames == ["Instructions", "Review"], "Unexpected sheets")
    require(
        not any(c.data_type == "f" for ws in wb for line in ws for c in line), "Unexpected formula"
    )
    intro = list(wb["Instructions"].values)
    require(
        intro[0][:2] == (f"C01  /  Reviewer {label}", role.capitalize() + " review"), "Wrong ballot"
    )
    require([(a, b) for a, b, _ in intro[1:-3]] == instructions(role, label), "Policy modified")
    require(
        all(
            q == b and isinstance(answer, str) and answer.strip() and not answer.startswith("=")
            for q, (_, b, answer) in zip(QUESTIONS, intro[-3:], strict=True)
        ),
        "Missing policy response",
    )
    entries = list(wb["Review"].values)
    require(list(entries[0]) == headers(role), "Unexpected columns")
    expected = {r[0]: (name, src, r) for name, src, r in assignments(role, label, root)}
    if subset is not None:
        expected = {uid: row for uid, row in expected.items() if row[:2] in subset}
        require(len(expected) == len(subset), "Unknown subset")
    result = {}
    for row in entries[1:]:
        require(row[0] in expected, "Changed or duplicate ID")
        name, src, cells = expected.pop(row[0])
        require(list(row[: len(cells)]) == cells, "Changed stimulus")
        answers = row[len(cells) : -1]
        require(
            all(a in options for a, options in zip(answers, OPTIONS[role], strict=True)),
            "Missing or invalid judgment",
        )
        if role == "cases" or label == "C" or "unclear" in answers or "yes" in answers:
            require(
                isinstance(row[-1], str) and row[-1].strip() and not row[-1].startswith("="),
                "Missing reason",
            )
        result[name, src] = answers
    require(not expected, "Missing cases")
    return result


def compare(root, role, files, out):
    left, right = [
        collect(root, role, label, path) for label, path in zip("AB", files, strict=True)
    ]
    labels = load(ROOT / "labels.json")
    with out.open("x", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["case", "source", "question", "A", "B", "provisional", "adjudicate"])
        for i in range(len(OPTIONS[role])):
            title = headers(role)[-1 - len(OPTIONS[role]) + i]
            for (name, source), answers in left.items():
                x, y = answers[i], right[name, source][i]
                target = labels[name]["target"] if role == "cases" else ""
                flag = x != y or "unclear" in (x, y) or (bool(target) and target != x) or x == "yes"
                w.writerow([name, source, title, x, y, target, flag])
            counts = [Counter(x[i] for x in result.values()) for result in (left, right)]
            n = len(left)
            agree = sum(left[k][i] == right[k][i] for k in left)
            chance = sum(counts[0][x] * counts[1][x] for x in counts[0]) / n**2
            kappa = (agree / n - chance) / (1 - chance) if chance < 1 else None
            print(title, agree, "of", n, "kappa", kappa)
            if role == "cases":
                for v in ("ask", "work"):
                    keys = [k for k in left if labels[k[0]]["target"] == v]
                    matched = sum(left[k][i] == right[k][i] == v for k in keys)
                    print(v, "both reviewers match provisional", matched, "of", len(keys))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("root", type=Path)
    p.add_argument("out", type=Path)
    p.add_argument("--role", choices=["cases", "notes"])
    p.add_argument("--score", type=Path, nargs=2)
    args = p.parse_args()
    if args.score:
        require(args.role, "Select cases or notes")
        compare(args.root, args.role, args.score, args.out)
    else:
        args.out.mkdir(exist_ok=False, parents=True)
        for role in OPTIONS:
            for label in "AB":
                create(args.root, args.out / f"C01-{role}-{label}.xlsx", role, label)
