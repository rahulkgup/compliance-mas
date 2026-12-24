"""Offline regression tests with invented records and a byte-token model double."""

import io
import json
import unittest
from array import array
from contextlib import redirect_stdout
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch

import answers
from agent import answer_prompt, digest, parse
from structured import structured


class ByteModel:
    """Emulate saved prefixes, checking the final token is left for decoding."""

    _model = SimpleNamespace(add_bos_token=lambda: False)

    def tokenize(self, text, **_kwargs):
        return list(text)

    def reset(self):
        self.input_ids = array("B")

    @property
    def n_tokens(self):
        return len(self.input_ids)

    def eval(self, tokens):
        self.input_ids.extend(tokens)

    def save_state(self):
        return SimpleNamespace(ids=self.input_ids[:], n_tokens=self.n_tokens)

    def load_state(self, state):
        self.input_ids = state.ids[:]

    def __call__(self, prompt, **_kwargs):
        data = prompt.encode()
        if self.input_ids.tobytes() != data[:-1]:
            raise AssertionError("Incorrect prefix or previous reply leaked into next prompt")
        self.eval(data[-1:] + b"stub")
        return {
            "choices": [{"text": "stub", "finish_reason": "stop"}],
            "usage": {"prompt_tokens": len(data)},
        }


class TestRunner(unittest.TestCase):
    def test_invalid_plans_keep_all_empty_context_calls(self):
        self.assertIsNone(parse("invalid plan"))
        tasks = [
            {"id": f"{q}-{i}", "question": f"Describe exhibit {q}.", "texts": []}
            for q in range(12)
            for i in range(7)
        ]
        with TemporaryDirectory() as d, patch.object(answers, "model", return_value=ByteModel()):
            src, dst = Path(d) / "input.json", Path(d) / "output.jsonl"
            src.write_text(json.dumps(tasks))
            with redirect_stdout(io.StringIO()):
                answers.run("unused", src, dst)
            rows = [json.loads(line) for line in dst.read_text().splitlines()]
        self.assertEqual(len(rows), len(tasks))
        self.assertEqual(
            {r["id"]: r["prompt_sha"] for r in rows},
            {t["id"]: digest(answer_prompt(t["question"], [])) for t in tasks},
        )

    def test_exact_subject_grant_and_field_order(self):
        docs = {
            "a": "Gallery for E2. Floor: mezzanine.",
            "b": "Gallery for E2. Wing: north.",
            "c": "Gallery for E20. Wing: west.",
        }
        query = ("e2", ["wing", "floor"])
        self.assertEqual(structured(query, ["a", "c"], docs), ("UNKNOWN | mezzanine", ["a"]))
        self.assertEqual(
            structured(query, ["a", "c", "b"], docs), ("north | mezzanine", ["b", "a"])
        )
        self.assertEqual(structured(query, [], docs), ("UNKNOWN | UNKNOWN", []))


if __name__ == "__main__":
    unittest.main()
