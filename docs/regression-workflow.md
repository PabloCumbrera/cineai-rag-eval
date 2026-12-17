# Use a regression gate with your own assistant

1. **Keep the test cases stable.** Start with one question backed by a known document, one ambiguous question, and one with no evidence. Store only permitted test questions and synthetic or stable source IDs. The evaluator does not judge answer prose.
2. **Capture a baseline.** Run the current version of your assistant and export one prediction per case: its decision and the IDs it cited. Freeze that output at the same case-set revision. If the documents or expected outcomes change, regenerate the baseline deliberately.
3. **Run the candidate on the same cases.** Export the candidate the same way after a prompt, retrieval or model change. Do not copy the baseline and change its expected outcomes; both outputs are observed results, separate from the case file.
4. **Gate the change.** Run the command below in CI; keep the inputs off the public repository if they contain real queries. Inspect the JSON failure details before changing or accepting a baseline.

```sh
python -m cineai_eval cases.jsonl candidate.jsonl --baseline baseline.jsonl --pretty
```

With a baseline, exit 0 means no new or changed failure. It does **not** mean every case passes: the root report still describes absolute accuracy and `comparison.ok` describes the gate. Exit 1 flags a new or changed failure, including a candidate with a missing or unexpected ID. Exit 2 flags invalid input, including a baseline that does not cover exactly the same case IDs. A failure whose decision or citation diff changes is reviewed even when the total failing-case count is unchanged.

## Offline demonstration

```sh
# Accepts the same known issue (an ambiguous title incorrectly produces abstention).
python -m cineai_eval examples/cases.jsonl examples/baseline.jsonl --baseline examples/baseline.jsonl --pretty

# Reports two additional failures: a missing prediction and a wrong source.
python -m cineai_eval examples/cases.jsonl examples/regression.jsonl --baseline examples/baseline.jsonl --pretty

# Reports that the known failure was fixed.
python -m cineai_eval examples/cases.jsonl examples/predictions.jsonl --baseline examples/baseline.jsonl --pretty
```

The example is synthetic; it does not claim that a real model produced these outputs. For a trace export, retain only the decision and cited IDs. Inspect your traces privately to diagnose retrieval misses or unsupported claims. If you evaluate a restricted or sensitive dataset, do not commit snapshots or upload them as public CI artifacts.
