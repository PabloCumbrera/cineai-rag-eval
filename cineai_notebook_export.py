"""Convert CineAI notebook results into the evaluator's JSONL format."""

import argparse
import json
import sys
from pathlib import Path


def unique_object(pairs):
    record = {}
    for key, value in pairs:
        if key in record:
            raise ValueError("duplicate JSON object key")
        record[key] = value
    return record


def to_prediction(case_id, result):
    """Project a notebook response to the small contract understood by the gate."""
    if not isinstance(case_id, str) or not case_id.strip():
        raise ValueError("id must be a non-empty string")
    if not isinstance(result, dict):
        raise ValueError("result must be an object")
    verification = result.get("needs_verification")
    if not isinstance(verification, bool):
        raise ValueError("needs_verification must be a boolean")
    raw_sources = result.get("sources")
    if not isinstance(raw_sources, list):
        raise ValueError("sources must be a list of objects with chunk_id")
    ids = []
    for source in raw_sources:
        chunk_id = source.get("chunk_id") if isinstance(source, dict) else None
        if not isinstance(chunk_id, str) or not chunk_id.strip():
            raise ValueError("each source must have a non-empty chunk_id")
        ids.append(chunk_id)
    if len(set(ids)) != len(ids):
        raise ValueError("duplicate source chunk_id")
    if verification and ids:
        raise ValueError("verification with citations does not imply a decision")
    if not verification and not ids:
        raise ValueError("an answer must have at least one validated citation")
    return {"id": case_id, "decision": "abstain" if verification else "answer", "sources": ids}


def read_export(path):
    records = []
    seen = set()
    with Path(path).open(encoding="utf-8-sig") as file:
        for index, line in enumerate(file, 1):
            if not line.strip():
                continue
            try:
                row = json.loads(line, object_pairs_hook=unique_object)
                if not isinstance(row, dict):
                    raise ValueError("expected an object with id and result")
                prediction = to_prediction(row.get("id"), row.get("result"))
                case_id = prediction["id"]
                if case_id in seen:
                    raise ValueError("duplicate case id")
                seen.add(case_id)
                records.append(prediction)
            except ValueError as exc:
                raise ValueError(f"line {index}: {exc}") from exc
    if not records:
        raise ValueError("export contains no records")
    return records


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("export", help="JSONL records with an id and CineAI result")
    args = parser.parse_args(argv)
    try:
        records = read_export(args.export)
    except (OSError, ValueError) as exc:
        print(f"Invalid notebook export: {exc}", file=sys.stderr)
        return 2
    for prediction in records:
        print(json.dumps(prediction, ensure_ascii=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
