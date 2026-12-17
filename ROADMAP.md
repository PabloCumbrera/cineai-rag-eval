# Roadmap

The first version is intentionally deterministic. The code is useful as a CI gate when real traces can be converted to the simple JSONL contract.

1. Add an adapter example from a sanitized MLflow trace export to the prediction format. Keep the evaluator dependency-free.
2. Add optional case labels and per-label reporting for policy, retrieval and citations, with fixtures for missing predictions.
3. Use the baseline gate with a real, sanitized trace export and document the first integration.

Please raise scope changes as an issue first. Initial maintenance priority: review PRs for changes to scoring, partial data handling and exit codes.
