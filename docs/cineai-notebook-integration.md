# Replay a CineAI notebook result in CI

Use this adapter with the public CineAI notebook's [`ask_cineai()` result contract](https://github.com/PabloCumbrera/preparacion_databricks_generative_AI/blob/2d8a089f13a1d138882be15af45d1cc3f60e25c1/Practicas/Practicas/05_Construimos_RAG_CineAI.py#L309-L373). That notebook validates citation IDs against retrieval before returning `sources`. The adapter uses those cited IDs, not the top-k retrieval list: a document can be retrieved without supporting the answer.

## Export the fields you need

In a workspace with the CineAI notebook configured, run this after defining `ask_cineai`. Keep the resulting file private unless you have checked that the case and chunk IDs are safe to share. Do not copy the notebook's full execution log.

```python
import json

# Use stable, reviewed cases. Never export answer prose, source URIs or prompts.
probes = [
    ("ticket-cancellation", "¿Puedo cancelar mi entrada 90 minutos antes de la sesión?"),
    ("unsupported-salary", "¿Cuál es el salario del director general de CineAI?"),
]

with open("cineai-export.jsonl", "w", encoding="utf-8") as file:
    for case_id, question in probes:
        result = ask_cineai(question)
        row = {
            "id": case_id,
            "result": {
                "needs_verification": result["needs_verification"],
                "sources": [{"chunk_id": s["chunk_id"]} for s in result["sources"]],
            },
        }
        file.write(json.dumps(row, ensure_ascii=False) + "\n")
```

Author the expected decisions and acceptable chunk IDs against the same corpus snapshot. Do not copy expected answers from the candidate run. Synthetic fixture IDs below will not match a live deployment. If a reindex changes IDs, review and refresh the expectations and baseline together.

For this notebook only, the adapter treats a response with validated citations and `needs_verification=false` as `answer`. `needs_verification=true` with no citations is the notebook's no-evidence fallback and maps to `abstain`. Mixed states stop with exit 2 rather than being silently reclassified. This notebook does not emit a separate clarification decision. For an agent that explicitly distinguishes it, export the [native evaluator contract](../README.md#format) instead.

## Reproduce the regression offline

The repository includes two synthetic exports shaped like the notebook's output. No Databricks workspace, model calls, customer data or credentials are required.

```sh
python -m cineai_notebook_export examples/notebook/export.jsonl > baseline.jsonl
python -m cineai_eval examples/notebook/cases.jsonl baseline.jsonl --pretty
python -m cineai_notebook_export examples/notebook/regression.jsonl > candidate.jsonl
python -m cineai_eval examples/notebook/cases.jsonl candidate.jsonl --baseline baseline.jsonl --pretty
```

- Baseline: **2/2 pass**, exit **0**.
- Candidate: **1/2 passes**, exit **1**. The ticket cancellation answer cites an accessibility chunk that was retrieved, but which is not the expected citation. The report lists both missing and unexpected IDs; the no-evidence case still passes.
- Malformed export: adapter exit **2**, with no partial prediction file on stdout. In CI, stop on a conversion error instead of evaluating the shell's redirected output.

This is a replay of a real interface with synthetic data, not a live benchmark, a claim of deployment, or a check that answer prose is correct.
