import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from cineai_eval import evaluate, read_jsonl

ROOT = Path(__file__).resolve().parents[1]
EXAMPLES = ROOT / "examples"


class RegressionTests(unittest.TestCase):
    def run_cli(self, cases, predictions):
        return subprocess.run(
            [sys.executable, "-m", "cineai_eval", str(cases), str(predictions)],
            cwd=ROOT, text=True, capture_output=True, check=False,
        )

    def test_passing_fixture(self):
        result = self.run_cli(EXAMPLES / "cases.jsonl", EXAMPLES / "predictions.jsonl")
        self.assertEqual(result.returncode, 0)
        self.assertEqual(json.loads(result.stdout)["passed"], 3)

    def test_source_order_is_ignored_but_extra_sources_fail(self):
        with tempfile.TemporaryDirectory() as directory:
            cases = Path(directory) / "cases.jsonl"
            predictions = Path(directory) / "predictions.jsonl"
            case = {"id": "pair", "decision": "answer", "sources": ["a", "b"]}
            cases.write_text(json.dumps(case) + "\n", encoding="utf-8")
            prediction = {**case, "sources": ["b", "a"]}
            predictions.write_text(json.dumps(prediction) + "\n", encoding="utf-8")
            result = self.run_cli(cases, predictions)
            self.assertEqual(result.returncode, 0)
            self.assertEqual(json.loads(result.stdout)["passed"], 1)

            prediction["sources"].append("c")
            predictions.write_text(json.dumps(prediction) + "\n", encoding="utf-8")
            result = self.run_cli(cases, predictions)
            self.assertEqual(result.returncode, 1)
            failure, = json.loads(result.stdout)["failures"]
            self.assertEqual(failure["errors"], ["wrong_sources"])
            self.assertEqual(failure["unexpected_sources"], ["c"])
            self.assertEqual(failure["missing_sources"], [])

    def test_model_regression_and_missing_prediction(self):
        result = self.run_cli(EXAMPLES / "cases.jsonl", EXAMPLES / "regression.jsonl")
        self.assertEqual(result.returncode, 1)
        report = json.loads(result.stdout)
        self.assertEqual(report["failed_cases"], 3)
        self.assertEqual(
            {error for row in report["failures"] for error in row["errors"]},
            {"wrong_decision", "wrong_sources", "missing_prediction"},
        )

    def test_extra_id_fails_without_inflating_failed_cases(self):
        report = evaluate({"a": ("abstain", set())}, {
            "a": ("abstain", set()), "b": ("abstain", set())
        })
        self.assertFalse(report["ok"])
        self.assertEqual(report["failed_cases"], 0)
        self.assertEqual(report["unexpected_predictions"], 1)

    def test_invalid_inputs(self):
        invalid = [
            '{"id":"a","decision":[],"sources":[]}',
            '{"id":"a","decision":"answer","sources":[]}',
            '{"id":"a","decision":"abstain","sources":["x"]}',
            '{"id":"a","decision":"answer","sources":["x","x"]}',
            '{"id":"a","id":"b","decision":"abstain","sources":[]}',
            '{"id":"a","decision":"abstain","sources":[]}\n' * 2,
            '["not an object"]',
        ]
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "input.jsonl"
            for value in invalid:
                with self.subTest(value=value):
                    path.write_text(value, encoding="utf-8")
                    with self.assertRaisesRegex(ValueError, "input.jsonl:"):
                        read_jsonl(path)

    def test_input_error_exit_code(self):
        result = self.run_cli(EXAMPLES / "cases.jsonl", EXAMPLES / "missing.jsonl")
        self.assertEqual(result.returncode, 2)
        self.assertFalse(result.stdout)
        self.assertIn("cineai-eval:", result.stderr)

    def test_empty_cases_do_not_pass(self):
        with self.assertRaisesRegex(ValueError, "no records"):
            evaluate({}, {})


if __name__ == "__main__":
    unittest.main()
