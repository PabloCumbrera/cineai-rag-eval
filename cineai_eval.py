"""Compare deterministic decision and citation fixtures without a model call."""
import argparse
import json
import sys
from pathlib import Path

DECISIONS = {"answer", "clarify", "abstain"}


def _unique_keys(pairs):
    item = {}
    for key, value in pairs:
        if key in item:
            raise ValueError(f"duplicate object key {key!r}")
        item[key] = value
    return item


def read_jsonl(path):
    records = {}
    with Path(path).open(encoding="utf-8-sig") as file:
        for index, line in enumerate(file, 1):
            if not line.strip():
                continue
            try:
                item = json.loads(line, object_pairs_hook=_unique_keys)
                if not isinstance(item, dict):
                    raise ValueError("expected an object")
                case_id = item.get("id")
                if not isinstance(case_id, str) or not case_id.strip():
                    raise ValueError("id must be a non-empty string")
                if case_id in records:
                    raise ValueError(f"duplicate id {case_id!r}")
                decision = item.get("decision")
                if not isinstance(decision, str) or decision not in DECISIONS:
                    raise ValueError("decision must be answer, clarify or abstain")
                sources = item.get("sources")
                if not isinstance(sources, list) or not all(
                    isinstance(source, str) and source.strip() for source in sources
                ):
                    raise ValueError("sources must be a list of non-empty strings")
                if len(set(sources)) != len(sources):
                    raise ValueError("source IDs must be unique")
                if decision == "answer" and not sources:
                    raise ValueError("an answer must cite at least one source")
                if decision != "answer" and sources:
                    raise ValueError("clarify and abstain must not cite sources")
                records[case_id] = (decision, set(sources))
            except ValueError as exc:
                raise ValueError(f"{path}:{index}: {exc}") from exc
    return records


def evaluate(cases, predictions):
    if not cases:
        raise ValueError("case file contains no records")
    failures = []
    passed = 0
    for case_id in sorted(cases):
        expected_decision, expected_sources = cases[case_id]
        if case_id not in predictions:
            failures.append({"id": case_id, "errors": ["missing_prediction"]})
            continue
        decision, sources = predictions[case_id]
        errors = []
        detail = {"id": case_id}
        if decision != expected_decision:
            errors.append("wrong_decision")
            detail.update(expected_decision=expected_decision, actual_decision=decision)
        if sources != expected_sources:
            errors.append("wrong_sources")
            detail.update(
                missing_sources=sorted(expected_sources - sources),
                unexpected_sources=sorted(sources - expected_sources),
            )
        if errors:
            failures.append({**detail, "errors": errors})
        else:
            passed += 1
    extra_ids = sorted(predictions.keys() - cases.keys())
    failures.extend({"id": case_id, "errors": ["unexpected_prediction"]} for case_id in extra_ids)
    return {
        "cases": len(cases),
        "passed": passed,
        "failed_cases": len(cases) - passed,
        "unexpected_predictions": len(extra_ids),
        "ok": not failures,
        "failures": failures,
    }


def compare_baseline(cases, candidate_report, baseline_predictions):
    """Report new or changed failures against a complete baseline snapshot."""
    mismatch_missing = sorted(cases.keys() - baseline_predictions.keys())
    mismatch_extra = sorted(baseline_predictions.keys() - cases.keys())
    if mismatch_missing or mismatch_extra:
        raise ValueError(
            "baseline must cover exactly the current case IDs: "
            f"missing={mismatch_missing!r}, unexpected={mismatch_extra!r}"
        )
    baseline_report = evaluate(cases, baseline_predictions)
    before = {failure["id"]: failure for failure in baseline_report["failures"]}
    after = {failure["id"]: failure for failure in candidate_report["failures"]}
    new = [after[case_id] for case_id in sorted(after.keys() - before.keys())]
    shared = sorted(before.keys() & after.keys())
    changed = [
        {"id": case_id, "before": before[case_id], "after": after[case_id]}
        for case_id in shared if before[case_id] != after[case_id]
    ]
    return {
        "ok": not new and not changed,
        "baseline_failed_cases": baseline_report["failed_cases"],
        "new_failures": new,
        "changed_failures": changed,
        "unchanged_failure_ids": [
            case_id for case_id in shared if before[case_id] == after[case_id]
        ],
        "resolved_failure_ids": sorted(before.keys() - after.keys()),
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cases")
    parser.add_argument("predictions")
    parser.add_argument("--pretty", action="store_true", help="indent the JSON report")
    parser.add_argument(
        "--baseline", help="previous predictions JSONL; fail only on new or changed failures",
    )
    args = parser.parse_args(argv)
    try:
        cases = read_jsonl(args.cases)
        report = evaluate(cases, read_jsonl(args.predictions))
        if args.baseline is not None:
            report["comparison"] = compare_baseline(cases, report, read_jsonl(args.baseline))
    except (OSError, ValueError) as exc:
        print(f"cineai-eval: {exc}", file=sys.stderr)
        return 2
    print(json.dumps(report, ensure_ascii=False, indent=2 if args.pretty else None))
    gate = report["comparison"] if args.baseline is not None else report
    return 0 if gate["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
