"""Replay the structured direct-lookup control using the original recorded permission sets.
Run python -B structured.py from the study folder. No store packages or weights required.
"""

from pathlib import Path

from verify import NATIVE, check, compare, fixtures, inspect_tools, recount


# Preserved from the original diagnostic harness.
def structured(request, permitted, docs):
    # Caller provides the subject and requested field names in order. No label, target ID or answer value.
    subject, fields = request
    values = {}
    sources = {}
    for i in permitted:
        head, body = docs[i].split(". ", 1)
        if head.rsplit(" for ", 1)[1].casefold() != subject.casefold():
            continue
        k, v = body.split(": ", 1)
        k = k.casefold()
        if k in fields:
            assert k not in values
            values[k] = v.removesuffix(".")
            sources[k] = i
    return " | ".join(values.get(f, "UNKNOWN") for f in fields), [
        sources[f] for f in fields if f in sources
    ]


def main():
    folder = Path("original")
    cases, search = fixtures(folder, "phi")
    events, _ = inspect_tools(cases, search, folder / "tools")
    rows = []
    for (sid, wording, grant, system), event in events.items():
        # Both stores share the grant list, so keep one copy per request.
        if system != NATIVE[0]:
            continue
        check(
            event["permitted"] == events[sid, wording, grant, NATIVE[1]]["permitted"],
            "stores disagree on permissions",
        )
        case = cases[sid]
        raw, ids = structured((case["subject"], case["fields"]), event["permitted"], case["docs"])
        control = {
            **event,
            "system": "Structured",
            "query": event["question"],
            "ids": ids,
            "trial": f"{sid}.{wording}.{int(grant)}.Structured",
        }
        rows.append(recount(case, control, {"raw": raw, "finish": "stop"}))
    compare(folder / "structured.csv", rows, "trial")
    check(len(rows) == 24 and all(r["joint"] for r in rows), "structured score changed")
    print("Direct subject and field lookup matched all 24 control rows.")


if __name__ == "__main__":
    main()
