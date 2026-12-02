# QueryPilot

**From natural language to database insights.**

QueryPilot is a multi-agent Text-to-SQL project that translates natural-language questions into PostgreSQL queries using LangGraph, hybrid Retrieval-Augmented Generation (RAG), Qdrant, and cross-encoder reranking. It combines retrieved business knowledge with live database metadata to construct query plans, generate SQL, validate it, and return database results.

> Development-stage project using the Chinook sample database. The validation layer is intentionally restrictive; it is not a complete production SQL security sandbox.

## Features

- Structured query understanding: intent, entities, metrics, filters, dates, and complexity.
- Hybrid retrieval: dense semantic embeddings and sparse lexical retrieval with Qdrant and LlamaIndex.
- Cross-encoder reranking using `BAAI/bge-reranker-base`.
- Live PostgreSQL schema inspection and verified join planning.
- Bounded corrective retrieval when additional documentation is needed.
- PostgreSQL SQL generation and deterministic SQLGlot validation.
- Restricted database access, read-only transactions, statement timeouts, and result limits.
- CLI interaction, per-node latency reporting, and in-memory conversation context.
- Retrieval-only mode for independent development of the RAG pipeline.

## Architecture

```mermaid
flowchart TD
    U[User question] --> A1[Agent 1: Supervisor]
    A1 -->|Database or knowledge query| A2[Agent 2: Knowledge Retrieval]
    A1 -->|Other intent| O[Routing or clarification response]
    A2 --> QB[Query builder]
    QB --> D[Dense search]
    QB --> S[Sparse search]
    D --> H[Hybrid fusion]
    S --> H
    H --> R[Cross-encoder reranking]
    R -->|Knowledge or retrieval-only mode| K[Return retrieval summary]
    R -->|Database query| DB[Inspect live PostgreSQL schema]
    DB --> A3[Agent 3: Schema Verification and Query Planning]
    A3 -->|Missing knowledge and retry available| QB
    A3 -->|Sufficient plan| A4[Agent 4: SQL Generation]
    A3 -->|Insufficient plan| F[Failure response]
    A4 --> A5[Agent 5: SQL Validation]
    A5 -->|Valid| E[Read-only SQL execution]
    A5 -->|Invalid| F
    E --> P[Response generation]
    P --> M[Conversation memory]
    K --> M
    O --> M
    F --> M
```

| Component | Responsibility |
| --- | --- |
| Agent 1 | Understand the question and determine the next action. |
| Agent 2 | Build retrieval queries, search Qdrant, rerank and deduplicate documents. |
| Agent 3 | Map logical concepts to live physical identifiers, verify columns and relationships, and produce a query plan. |
| Agent 4 | Generate PostgreSQL SQL from the verified plan. |
| Agent 5 | Parse and validate SQL, restrict operations and enforce row limits. |
| Execution engine | Revalidate and execute SQL through SQLAlchemy and Psycopg. |
| Response component | Format database results as scalar answers or tables. |

Hybrid retrieval improves candidate coverage by combining semantic and lexical matching. The cross-encoder then jointly scores query-document pairs to improve relevance ranking. Live schema inspection remains authoritative for physical table and column names. Simple questions may not need the full retrieval pipeline; adaptive retrieval is a potential optimization.

## Technology stack

| Layer | Technology |
| --- | --- |
| Language and dependency management | Python, uv |
| Agent orchestration | LangGraph, LangChain |
| Structured outputs | Pydantic |
| LLM and dense embeddings | OpenAI |
| Retrieval | LlamaIndex, Qdrant |
| Sparse retrieval | SPLADE or BM25, depending on matching ingestion/retrieval configuration |
| Reranking | Sentence Transformers, BGE reranker |
| Database | PostgreSQL 16, Chinook dataset |
| Database access | SQLAlchemy, Psycopg 3 |
| SQL parsing | SQLGlot |
| Database infrastructure | Docker Compose |

## Project structure

The following reflects the project layout discussed during development; adjust paths if your checkout differs.

```text
QueryPilot/
├── dataset/
│   └── chinook_rag_markdown/
│       └── tables/             # Schema and business documentation
├── init/
│   └── chinook.sql             # PostgreSQL initialization script
├── src/
│   ├── config.py
│   ├── models.py
│   ├── ingestion.py
│   ├── retriever.py
│   ├── query_builder.py
│   ├── agent/
│   │   ├── Supervisor.py       # Supervisor prompt and helpers
│   │   ├── supervisor_agent.py
│   │   ├── knowledge_retrieval.py
│   │   ├── schema_verification.py
│   │   ├── sql_generation.py
│   │   └── response_generation.py
│   ├── database/
│   │   ├── connection.py
│   │   ├── schema_inspector.py
│   │   ├── sql_validator.py
│   │   └── sql_executor.py
│   ├── workflow/
│   │   ├── state.py
│   │   └── graph.py
│   └── utils/
│       └── logger.py
├── docker-compose.yml
├── main.py
├── pyproject.toml
├── uv.lock
├── .env.example               # Recommended public configuration template
└── README.md
```

## Getting started

### 1. Prerequisites

- Git
- [uv](https://docs.astral.sh/uv/getting-started/installation/)
- [Docker](https://docs.docker.com/get-docker/) with Docker Compose v2
- An OpenAI API key and access to the configured models
- A Qdrant instance (for example, Qdrant Cloud) and its connection credentials
- Python version compatible with the repository's `pyproject.toml` and lockfile

Install uv if necessary (choose the command for your operating system):

**Windows PowerShell**

```powershell
irm https://astral.sh/uv/install.ps1 | iex
```

**Linux/macOS**

```bash
curl -LsSf https://astral.sh/uv/install.sh | sh
```

### 2. Clone and install dependencies

Replace the placeholder with your actual GitHub repository URL.

```bash
git clone https://github.com/YOUR_USERNAME/QueryPilot.git
cd QueryPilot
uv sync --locked
```

Commit `pyproject.toml` and `uv.lock` so other developers can reproduce the environment. If the lockfile has not yet been created, run `uv sync` and commit the resulting `uv.lock`.

For future dependency additions, use `uv add <package>` rather than manually installing packages into the virtual environment.

### 3. Configure environment variables

Create a local `.env` file in the project root. The following is a sample configuration based on the project interfaces; match variable names and embedding dimensions to your actual `src/config.py`.

```dotenv
# OpenAI
OPENAI_API_KEY=replace_with_your_key
LLM_MODEL=replace_with_your_supported_model
REASONING_EFFORT=low
EMBEDDING_MODEL=text-embedding-3-small
EMBEDDING_DIMENSION=1536

# Qdrant
DB_URL=https://your-qdrant-cluster.example.com
DB_API_KEY=replace_with_your_qdrant_key

# Docker PostgreSQL administrator (initialization only)
POSTGRES_DB=chinook
POSTGRES_USER=admin
POSTGRES_PASSWORD=replace_with_strong_admin_password

# QueryPilot PostgreSQL application user
DATABASE_HOST=localhost
DATABASE_PORT=5432
DATABASE_NAME=chinook
DATABASE_USER=querypilot_reader
DATABASE_PASSWORD=replace_with_strong_reader_password
DATABASE_SCHEMA=public
DATABASE_DIALECT=postgresql
```

Keep the real `.env` private. A public `.env.example` should contain placeholders only. The administrator and application user passwords should be different.

### 4. Start PostgreSQL with Docker Compose

The following is a recommended Compose configuration for local development. Ensure `init/chinook.sql` exists before starting the container.

```yaml
services:
  postgres:
    image: postgres:16
    container_name: chinook-postgres
    restart: unless-stopped
    environment:
      POSTGRES_DB: ${POSTGRES_DB}
      POSTGRES_USER: ${POSTGRES_USER}
      POSTGRES_PASSWORD: ${POSTGRES_PASSWORD}
    ports:
      - "127.0.0.1:5432:5432"
    volumes:
      - postgres_data:/var/lib/postgresql/data
      - ./init/chinook.sql:/docker-entrypoint-initdb.d/01-chinook.sql:ro
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U $$POSTGRES_USER -d $$POSTGRES_DB"]
      interval: 5s
      timeout: 5s
      retries: 5

volumes:
  postgres_data:
```

Start the database and check its status:

```bash
docker compose up -d
docker compose ps
docker compose logs postgres
```

The initialization SQL runs only when PostgreSQL initializes an empty data volume. Changing `POSTGRES_PASSWORD` later does not automatically change the password of an existing database role. The named volume preserves data across container restarts.

### 5. Create a restricted PostgreSQL user for QueryPilot

Do not connect an LLM-driven application using the administrator account. Open a PostgreSQL terminal using the administrator role:

```bash
docker compose exec postgres psql -U admin -d chinook
```

Run the following commands **inside psql**. They create a dedicated login role with read access to the current Chinook tables. The role is not a superuser and receives no write permissions through these grants.

```sql
CREATE ROLE querypilot_reader
    WITH LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION;
```

Set the password interactively (avoid recording it in SQL command history):

```text
\password querypilot_reader
```

Enter the same reader password you intend to use in `DATABASE_PASSWORD` in `.env`.

```sql
GRANT CONNECT ON DATABASE chinook TO querypilot_reader;
GRANT USAGE ON SCHEMA public TO querypilot_reader;

GRANT SELECT ON TABLE
    public.artist,
    public.album,
    public.track,
    public.genre,
    public.media_type,
    public.playlist,
    public.playlist_track,
    public.customer,
    public.employee,
    public.invoice,
    public.invoice_line
TO querypilot_reader;

ALTER ROLE querypilot_reader IN DATABASE chinook
    SET default_transaction_read_only = on;

ALTER ROLE querypilot_reader IN DATABASE chinook
    SET statement_timeout = '10s';

ALTER ROLE querypilot_reader IN DATABASE chinook
    SET search_path = public;
```

If the role already exists, skip `CREATE ROLE` and update its password or grants as needed. The explicit table list matches the current lowercase snake_case Chinook schema. New tables require an explicit grant; do not automatically grant access to future sensitive tables.

Verify the role and exit:

```text
\du querypilot_reader
\q
```

Test the application role over a password-authenticated connection (enter the reader password when prompted):

```bash
docker compose exec postgres psql -h 127.0.0.1 -U querypilot_reader -d chinook -W
```

```sql
SELECT current_user, current_database();
SHOW default_transaction_read_only;
SHOW statement_timeout;
SELECT COUNT(*) AS artist_count FROM public.artist;
SELECT name FROM public.artist WHERE artist_id = 1;
```

```text
\q
```

The standard Chinook dataset typically returns 275 artists and `AC/DC` for artist ID 1; verify the actual loaded data rather than relying on these example values.

**Security note:** Read-only defaults are not a complete security boundary. Keep the role's effective privileges restricted (including inherited and `PUBLIC` privileges), enforce read-only transactions in the executor, restrict accessible tables and functions, and use query timeouts. The grants above assume a fresh local Chinook installation without additional privileges for this role. Do not use real sensitive data without further access controls.

### 6. Verify the Python database integration

```bash
uv run python -m src.database.connection
uv run python -m src.database.schema_inspector
```

The expected schema is `public`, containing 11 Chinook tables. The connection should report `querypilot_reader` as the database user.

### 7. Index the RAG documentation in Qdrant

Configure the Qdrant endpoint, API key, dense embedding model and sparse encoder in the existing configuration. Use a separate development collection if you are experimenting.

```bash
uv run python -m src.ingestion
```

Test retrieval independently:

```bash
uv run python -m src.retriever
```

The current design uses a `chinook_db` collection. Ingestion and retrieval must agree on collection name, vector names, embedding model, vector dimensions, and sparse encoding method. SPLADE and BM25 vectors are not interchangeable. If changing embedding models or vector configuration, reindex into a new collection or intentionally rebuild the old one. Do not delete existing collections without confirming that the source documents are recoverable.

Keep Markdown schema documentation aligned with the actual PostgreSQL identifiers (`artist`, `artist_id`, `invoice_line`, etc.). Agent 3 should use live metadata as the source of truth when documentation differs.

### 8. Run QueryPilot

Ensure the main workflow is configured for SQL execution:

```python
workflow = QueryPilotWorkflow(
    retrieval_only=False,
    allowed_tables={
        "artist", "album", "track", "genre", "media_type",
        "playlist", "playlist_track", "customer", "employee",
        "invoice", "invoice_line",
    },
)
```

```bash
uv run main.py
```

Set `retrieval_only=True` to test Agent 1 and Agent 2 without executing SQL.

## Example queries

| Natural-language question | Expected operation |
| --- | --- |
| How many artists are there? | COUNT |
| What is the name of artist with ID 1? | SELECT with WHERE |
| How many albums does each artist have? | JOIN, GROUP BY, COUNT |
| Which genre has the most tracks? | JOIN, aggregation, ranking |
| Show the top five artists by revenue. | Multi-table joins and aggregation |

Illustrative CLI output:

```text
Ask a question: What is the name of artist with ID 1?

AGENT 1: DATABASE_QUERY
AGENT 2: Retrieved schema documentation
AGENT 3: Verified artist table and artist_id filter
AGENT 4: Generated SQL
AGENT 5: SQL validation passed

SELECT name FROM artist WHERE artist_id = 1 LIMIT 100;

FINAL ANSWER
Name: AC/DC
```

This is an example, not a recorded successful end-to-end execution.

The CLI also supports `exit`, `reset`, and `graph` in the latest proposed main implementation.

## Testing and troubleshooting

| Symptom | Check |
| --- | --- |
| PostgreSQL connection refused | `docker compose ps`, port 5432, and database host |
| Authentication failed | Reader role password and `.env` credentials |
| No permitted tables | Correct schema and lowercase table allowlist |
| Qdrant vector mismatch | Same embedding and sparse configuration for ingestion and retrieval |
| `numpy.float32` checkpoint error | Convert reranker scores and metadata to native Python types |
| Only documents returned | Set `retrieval_only=False` for database queries |
| Invalid SQL | Check verified query plan, SQLGlot validation errors and live schema |
| Slow first request | Initial embedding and reranker model loading; compare warm requests separately |

Use `uv run python -m src.agent.supervisor_agent` and `uv run python -m src.query_builder` to test the upstream components independently if those modules retain their CLI entry points.

## Security and repository hygiene

Add these entries to `.gitignore` before pushing:

```gitignore
.env
.env.*
!.env.example
.venv/
__pycache__/
*.py[cod]
.pytest_cache/
*.log
```

Do not commit real API keys, database passwords, private database dumps, or sensitive logs. If credentials were previously committed, rotate them and remove them from Git history as appropriate. Commit the dependency manifest, lockfile, example configuration, and publicly shareable source data. Confirm the redistribution terms of the dataset and model dependencies before publishing.

Stop the database without removing its data:

```bash
docker compose down
```

Avoid `docker compose down -v` unless you intentionally want to delete the PostgreSQL data volume.

## Roadmap

- Adaptive retrieval based on query requirements and complexity.
- Parallel or batched retrieval and reranking to reduce latency.
- Improved schema documentation ingestion and business metric definitions.
- Stronger semantic validation of generated SQL against the verified plan.
- Grounded natural-language answers for knowledge queries.
- Persistent conversation memory and improved follow-up handling.
- Automated evaluation: Recall@K, Precision@K, MRR, SQL execution accuracy, answer correctness, guardrail rejection rate, and p50/p95 latency.

## References

- [uv project documentation](https://docs.astral.sh/uv/guides/projects/)
- [LangGraph](https://docs.langchain.com/oss/python/langgraph/overview)
- [LlamaIndex](https://docs.llamaindex.ai/)
- [Qdrant](https://qdrant.tech/documentation/)
- [PostgreSQL 16 documentation](https://www.postgresql.org/docs/16/)
- [SQLGlot](https://github.com/tobymao/sqlglot)
- [Chinook sample database](https://github.com/lerocha/chinook-database)

## License

Choose a license and add the corresponding `LICENSE` file before distributing the project. No license is asserted by this README.
