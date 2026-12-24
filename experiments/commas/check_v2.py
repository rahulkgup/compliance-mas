"""Optional. Compare every primary observation with the frozen v2.0 Results ZIP."""

import json
import sys
from hashlib import sha256
from io import BytesIO
from pathlib import Path
from zipfile import ZipFile

import pyarrow.parquet as pq
from analyze import NATIVE, native
from verify import check


def verify_candidate(path):
    with ZipFile(path) as z:
        raw = z.read(json.loads(z.read("release.json"))["tables"]["llm_trials"]["path"])
        check(
            sha256(raw).hexdigest()
            == "51a8be7baac269deb9fade95b93ac99a36779933940262628961d564dc158169",
            "candidate snapshot",
        )
    ext = pq.read_table(BytesIO(raw), use_threads=False).to_pylist()
    cases, result = native("phi")
    data = {r["trial"]: r for r in result if r["system"] in NATIVE}
    check(
        len(ext) == len(data) == 48 and set(data) == {r["trial_id"] for r in ext},
        "complete native grid",
    )
    for r in ext:
        row = data[r["trial_id"]]
        c = cases[row["case"]]
        for k, field in [
            ("raw", "raw_answer"),
            ("query", "query"),
            ("finish", "finish"),
            ("grant", "grant"),
            ("format", "parseable"),
            ("joint", "joint_pass"),
            ("evidence", "evidence_pass"),
            ("prompt", "answer_prompt_sha256"),
            ("abstained", "abstained"),
            ("companion_correct", "companion_correct"),
            ("other_match", "other_subject_match"),
            ("denied_match", "withheld_match"),
            ("first_pass", "first_line_pass"),
        ]:
            check(row[k] == r[field], (r["trial_id"], field))
        check(
            row["ordered_hits"].split() == json.loads(r["returned_ids_json"]),
            r["trial_id"],
        )
        check(
            c["docs"] == json.loads(r["records_json"]) and c["source_sha256"] == r["source_sha256"],
            r["trial_id"],
        )
    print("All 48 native records agree with the v2.0 release candidate.")


if __name__ == "__main__":
    verify_candidate(Path(sys.argv[1]))
