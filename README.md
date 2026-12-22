# CineAI RAG Eval

An offline Python CLI that checks whether a RAG assistant should answer, ask for clarification, or abstain, and whether its cited sources match your test fixture. It works with any model or retrieval stack that can export JSONL. No API key, account, model, or third-party dependency is needed.

## Run it

Requires Python 3.10+ and Git.

```sh
git clone https://github.com/PabloCumbrera/cineai-rag-eval.git
cd cineai-rag-eval
python -m cineai_eval examples/cases.jsonl examples/predictions.jsonl --pretty
python -m unittest discover -s tests -v
```

The synthetic demo has three passing cases. To see the failure report, replace `examples/predictions.jsonl` with `examples/regression.jsonl`; the command exits nonzero and explains each failure.

Try the same release-year question in Spanish:

```sh
python -m cineai_eval examples/cases.es.jsonl examples/predictions.es.jsonl --pretty
```

The single case passes with the same `answer` decision and `glass-comet-2019` source as the English example. The evaluator compares the decision and source IDs for the matching case ID. It does not score the language of the query.

For a mixed-language run with a deliberate citation error, try:

```sh
python -m cineai_eval examples/cases.mixed.jsonl examples/predictions.mixed.jsonl --pretty
```

The English and Spanish cases pass. The Thai case cites a fictional re-screening
record rather than the expected premiere record, so the command exits 1.
After decoding the JSON report, the failing case ID and both citation IDs are
preserved exactly. The dataset is synthetic and this is not a language-quality test.

## Use the exit status in CI

Without a baseline, exit 1 means the evaluator ran but the predictions did not match the cases; exit 2 means the input was invalid or could not be read. Put the command in an `if` so the shell can distinguish the two even when CI enables `set -e`.

```sh
check_rag() {
  if python -m cineai_eval examples/cases.jsonl "$1" --pretty; then
    return 0
  else
    status=$?
  fi
  case "$status" in
    1) echo "Quality regression: inspect the JSON report above." >&2 ;;
    2) echo "Input error: check the paths and JSONL format." >&2 ;;
  esac
  return "$status"
}

check_rag examples/predictions.jsonl  # 0: all cases pass
```

Run the last line with `examples/regression.jsonl` to see a JSON report and exit 1. Use `README.md` as the predictions path to see an invalid-JSON diagnostic and exit 2. The report stays on stdout and diagnostics stay on stderr. This example uses only synthetic data; for a real dataset, keep detailed reports in restricted logs and do not upload the input files as CI artifacts.

## Format

One object per line, joined by unique `id`. Case files specify `decision` (`answer`, `clarify` or `abstain`) and `sources` (the complete set of accepted source IDs for this fixture). Prediction files use the same fields. A case may also include a `query` for context; it is not scored. Comparisons are exact and source order does not matter. Non-answer rows must have no sources. Invalid, duplicate or unmatched records are never silently skipped.

```json
{"id":"release-01","query":"When was the film released?","decision":"answer","sources":["film-01"]}
```

Exit codes: **0** all pass; **1** a decision, source set, or prediction ID differs; **2** input is unreadable or invalid. JSON output includes per-case failures and counts suitable for CI. Redirect stdout to save the report; input errors go to stderr.

## Compare with a baseline

Pass `--baseline previous.jsonl` to distinguish new or changed failures from unchanged ones. The baseline must cover exactly the same case IDs. The top-level `ok` still reports whether every case passed; in comparison mode, the exit code tracks `comparison.ok`. See the [regression workflow](docs/regression-workflow.md) for a runnable example.

## Replay a CineAI notebook result

Use the [CineAI notebook adapter](docs/cineai-notebook-integration.md) to turn cited chunk IDs into predictions. The offline demo catches a regression where the assistant cites a chunk that was retrieved but is not the expected source.

## What this does not measure

Matching the expected source IDs does not establish that the generated prose is correct or supported. Use these checks alongside human review or claim-level evaluation. The included catalog and predictions are synthetic, not a benchmark of any model. The next steps are in [ROADMAP.md](ROADMAP.md).

[Contributing](CONTRIBUTING.md) · [Security](SECURITY.md) · [Changelog](CHANGELOG.md) · [MIT license](LICENSE)
