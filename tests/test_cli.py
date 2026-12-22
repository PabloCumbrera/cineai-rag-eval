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
    def run_cli(self, cases, predictions, *flags):
        return subprocess.run(
            [sys.executable, "-m", "cineai_eval", str(cases), str(predictions), *map(str, flags)],
            cwd=ROOT, text=True, capture_output=True, check=False,
        )

    def test_passing_fixture(self):
        result = self.run_cli(EXAMPLES / "cases.jsonl", EXAMPLES / "predictions.jsonl")
        self.assertEqual(result.returncode, 0)
        self.assertEqual(json.loads(result.stdout)["passed"], 3)

    def test_mixed_language_fixture_preserves_ids_and_sources_in_json_report(self):
        result = self.run_cli(EXAMPLES / "cases.mixed.jsonl", EXAMPLES / "predictions.mixed.jsonl")
        self.assertEqual(result.returncode, 1)
        self.assertEqual(result.stderr, "")
        report = json.loads(result.stdout)
        self.assertEqual(report["passed"], 2)
        self.assertEqual(report["failed_cases"], 1)
        failure, = report["failures"]
        self.assertEqual(failure["id"], "รอบฉาย-th")
        self.assertEqual(failure["errors"], ["wrong_sources"])
        self.assertEqual(failure["missing_sources"], ["คลัง-รอบปฐมทัศน์"])
        self.assertEqual(failure["unexpected_sources"], ["คลัง-ฉายซ้ำ"])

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

    def test_same_baseline_failure_does_not_block(self):
        baseline = EXAMPLES / "baseline.jsonl"
        result = self.run_cli(EXAMPLES / "cases.jsonl", baseline, "--baseline", baseline)
        self.assertEqual(result.returncode, 0)
        report = json.loads(result.stdout)
        self.assertFalse(report["ok"])
        self.assertTrue(report["comparison"]["ok"])
        self.assertEqual(report["comparison"]["unchanged_failure_ids"], ["ambiguous"])

    def test_new_failures_block_even_when_one_failure_is_unchanged(self):
        result = self.run_cli(EXAMPLES / "cases.jsonl", EXAMPLES / "regression.jsonl",
                              "--baseline", EXAMPLES / "baseline.jsonl")
        self.assertEqual(result.returncode, 1)
        comparison = json.loads(result.stdout)["comparison"]
        self.assertFalse(comparison["ok"])
        self.assertEqual([row["id"] for row in comparison["new_failures"]], ["absent", "known"])
        self.assertEqual(comparison["unchanged_failure_ids"], ["ambiguous"])

    def test_resolved_failure_is_reported(self):
        result = self.run_cli(EXAMPLES / "cases.jsonl", EXAMPLES / "predictions.jsonl",
                              "--baseline", EXAMPLES / "baseline.jsonl")
        self.assertEqual(result.returncode, 0)
        self.assertEqual(json.loads(result.stdout)["comparison"]["resolved_failure_ids"], ["ambiguous"])

    def test_incomplete_or_extra_baseline_is_an_input_error(self):
        incomplete = EXAMPLES / "regression.jsonl"
        with tempfile.TemporaryDirectory() as directory:
            extra = Path(directory) / "extra.jsonl"
            extra.write_text(
                (EXAMPLES / "baseline.jsonl").read_text(encoding="utf-8")
                + '{"id":"extra","decision":"abstain","sources":[]}\n',
                encoding="utf-8",
            )
            for baseline in (incomplete, extra):
                with self.subTest(baseline=baseline):
                    result = self.run_cli(EXAMPLES / "cases.jsonl", EXAMPLES / "predictions.jsonl",
                                          "--baseline", baseline)
                    self.assertEqual(result.returncode, 2)
                    self.assertIn("baseline must cover exactly", result.stderr)
                    self.assertEqual(result.stdout, "")

    def test_changed_failure_blocks_even_if_total_failed_count_is_unchanged(self):
        baseline = EXAMPLES / "baseline.jsonl"
        candidate = '[{"id":"known","decision":"answer","sources":["glass-comet-2019"]},' \
                    '{"id":"ambiguous","decision":"answer","sources":["blue-signal-2021"]},' \
                    '{"id":"absent","decision":"abstain","sources":[]}]'
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "predictions.jsonl"
            path.write_text("\n".join(map(json.dumps, json.loads(candidate))) + "\n", encoding="utf-8")
            result = self.run_cli(EXAMPLES / "cases.jsonl", path, "--baseline", baseline)
            self.assertEqual(result.returncode, 1)
            report = json.loads(result.stdout)
            self.assertEqual(report["failed_cases"], 1)
            comparison = report["comparison"]
            self.assertEqual(comparison["baseline_failed_cases"], 1)
            failure, = comparison["changed_failures"]
            self.assertEqual(failure["id"], "ambiguous")
            self.assertEqual(failure["before"]["actual_decision"], "abstain")
            self.assertEqual(failure["after"]["actual_decision"], "answer")

    def test_empty_cases_do_not_pass(self):
        with self.assertRaisesRegex(ValueError, "no records"):
            evaluate({}, {})


if __name__ == "__main__":
    unittest.main()
