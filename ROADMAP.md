# Roadmap

The first version is intentionally deterministic. The code is useful as a CI gate when real traces can be converted to the simple JSONL contract.

1. Extend the dependency-free [notebook adapter](docs/cineai-notebook-integration.md) with an example for sanitized MLflow exports.
2. Add optional case labels and per-label reporting for policy, retrieval and citations, with fixtures for missing predictions.
3. Run the notebook integration against a live, reviewed CineAI export. The current demonstration uses synthetic fixtures and does not measure live-model quality.

Please raise scope changes as an issue first. Initial maintenance priority: review PRs for changes to scoring, partial data handling and exit codes.
