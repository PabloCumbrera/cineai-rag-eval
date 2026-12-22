import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from cineai_notebook_export import to_prediction

ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / "examples" / "notebook"


class NotebookExportTests(unittest.TestCase):
    def run_module(self, name, *args):
        return subprocess.run(
            [sys.executable, "-m", name, *map(str, args)],
            cwd=ROOT, capture_output=True, text=True, check=False,
        )

    def test_adapter_discards_answer_text_metadata_and_unused_retrieval(self):
        actual = to_prediction("case", {
            "needs_verification": False,
            "answer": "do not export the generated text",
            "retrieved_chunk_ids": ["right", "unused"],
            "sources": [{"chunk_id": "right", "source_uri": "private-uri"}],
        })
        self.assertEqual(actual, {"id": "case", "decision": "answer", "sources": ["right"]})

    def test_invalid_or_ambiguous_outputs_do_not_pass_as_abstentions(self):
        cases = [
            {"needs_verification": "true", "sources": []},
            {"needs_verification": True, "sources": [{"chunk_id": "not-necessarily-an-abstention"}]},
            {"needs_verification": False, "sources": []},
            {"needs_verification": True, "sources": "none"},
            {"needs_verification": False, "sources": [{"chunk_id": ""}]},
            {"needs_verification": False, "sources": [{"chunk_id": "a"}, {"chunk_id": "a"}]},
        ]
        for result in cases:
            with self.subTest(result=result), self.assertRaises(ValueError):
                to_prediction("case", result)

    def test_bad_second_row_leaves_stdout_empty(self):
        valid = '{"id":"case","result":{"needs_verification":true,"sources":[]}}'
        for second in (valid, '{"id":"dup","id":"other","result":{}}', '{}'):
            with self.subTest(second=second), tempfile.TemporaryDirectory() as work:
                inp = Path(work) / "export.jsonl"
                inp.write_text(valid + "\n" + second + "\n", encoding="utf-8")
                result = self.run_module("cineai_notebook_export", inp)
                self.assertEqual(result.returncode, 2)
                self.assertIn("line 2", result.stderr)
                self.assertEqual(result.stdout, "")

    def test_baseline_gate_catches_wrong_but_retrieved_citation(self):
        with tempfile.TemporaryDirectory() as work:
            for name in ("export", "regression"):
                converted = self.run_module("cineai_notebook_export", FIXTURES / f"{name}.jsonl")
                self.assertEqual(converted.returncode, 0, converted.stderr)
                (Path(work) / f"{name}.jsonl").write_text(converted.stdout, encoding="utf-8")
            baseline = Path(work) / "export.jsonl"
            failed = Path(work) / "regression.jsonl"
            cases = FIXTURES / "cases.jsonl"
            good_run = self.run_module("cineai_eval", cases, baseline)
            self.assertEqual(good_run.returncode, 0)
            self.assertEqual(json.loads(good_run.stdout)["passed"], 2)
            result = self.run_module("cineai_eval", cases, failed, "--baseline", baseline)
            self.assertEqual(result.returncode, 1, result.stderr)
            report = json.loads(result.stdout)
            self.assertEqual(report["passed"], 1)
            failure, = report["failures"]
            self.assertEqual(failure["id"], "ticket-cancellation")
            self.assertEqual(failure["errors"], ["wrong_sources"])
            self.assertEqual(failure["missing_sources"], ["synthetic-cancellation-window"])
            self.assertEqual(failure["unexpected_sources"], ["synthetic-accessibility"])

    def test_unicode_case_ids_round_trip(self):
        with tempfile.TemporaryDirectory() as work:
            inp = Path(work) / "unicode.jsonl"
            inp.write_text('{"id":"sesión","result":{"needs_verification":true,"sources":[]}}\n',
                           encoding="utf-8")
            result = self.run_module("cineai_notebook_export", inp)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(json.loads(result.stdout)["id"], "sesión")
