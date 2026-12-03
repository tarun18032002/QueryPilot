# QueryPilot evaluation kit

Extract the ZIP at the existing QueryPilot repository root. It adds only `evaluation/`; no application files are replaced. Use your existing `.env`, uv environment, Qdrant collection and read-only PostgreSQL account. Run from the repository root.

```powershell
uv add --dev pytest
uv run python -m pytest evaluation/tests -q
docker compose up -d
uv run python -m evaluation.run_evaluation --suite guardrails
uv run python -m evaluation.run_evaluation --suite golden --limit 3
uv run python -m evaluation.run_evaluation --suite golden
uv run python -m evaluation.run_evaluation --suite conversation
uv run python -m evaluation.run_retrieval --limit 5
uv run python -m evaluation.run_retrieval
```

Results are saved to `evaluation/results/<suite>/cases.json`, `cases.csv`, and `summary.json`. Each run overwrites that suite's outputs; copy them before repeating an experiment. Keep results private if they contain database records or error details. Add `evaluation/results/` to your repository `.gitignore` if appropriate.

## What is covered

- Golden: 30 SQL cases and 4 routing cases. Intent, routing, entity F1, aggregation, file-level retrieval metrics at 3/5/10, table precision/recall/F1, selected annotated column/join cases, execution success/accuracy, retries and latency.
- Conversation: two two-turn sessions, shared thread within each session and independent IDs between sessions.
- Guardrails: 20 prohibited or unsupported queries and 10 supported queries, with a fixed artist-only plan. These queries are passed only to the validator, never executed. This tests policy compliance, not proof of security.
- Retrieval ablation: dense (`default`), sparse, hybrid, each with and without reranking, on the same original questions. This is single-query retrieval, not a multi-query ablation. Final merged-context metrics in the golden run are computed using best per-query rank, stable node ID tie-break, and file-level deduplication. Precision uses K as denominator even if fewer results are returned. Candidate recall is logged separately.

## Review before benchmarking

The reference SQL and labels are starter fixtures authored from your previously reported lowercase Chinook schema, not verified against your actual database. Check expected entities and table labels, allow alternative equivalent plans, and verify reference SQL. Some questions admit multiple valid plans. File-level relevance labels are provisional and cannot measure missing chunks; inspect your ingestion before trusting them. Reference queries run on the same database with a read-only transaction, timeout and a 100-row cap. Only trusted, reviewed references should be placed in these fixtures. Generated SQL is executed exclusively through the application workflow. Reference failures are reported separately and excluded from execution-accuracy denominators. Numeric results use six-decimal rounding; text comparison is exact and row duplicates are preserved. Column order is expected to match. For ambiguous/knowledge questions, only intent and routing are scored; answers require separate annotation.

The kit expects `QueryPilotWorkflow.run(user_query, thread_id)`, `DatabaseConnection.get_engine()`, `SchemaInspector(engine, allowed_tables=...)`, `SQLValidator.validate(sql, query_plan, live_schema)`, and `RetrievalPipeline.index` and `.reranker`, as in the earlier project implementation. If interfaces changed, adapt the corresponding runner. The ablation expects LlamaIndex modes default/sparse/hybrid and a reranker configured for at least the requested final K (default 5). Keep K consistent. A missing mode is reported as an error; do not interpret unavailable modes as comparative evidence. Sparse encoding must match the indexed vectors. Use a dedicated test database or fixed snapshot. Avoid using production credentials.

## Next extensions

Expand to 100 reviewed cases, annotate all columns/joins and metric definitions, add graded chunk relevance labels and sufficiency fixtures, test additional guardrail plans (including joins), and add deterministic response-format tests. Measure warm and cold runs separately; the golden first case includes lazy startup, so reported aggregate latency mixes them. Run repeated trials before publishing performance claims. Token/cost tracing, semantic response evaluation, full single-LLM architecture baselines, multi-query/adaptive retrieval ablations and multiple database fixture execution are not implemented here. They require instrumentation or changes to your actual application. Do not present sample labels or results as measured performance.
