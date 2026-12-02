# Chinook RAG Knowledge Base

This folder contains Markdown knowledge documents for a natural-language assistant that answers questions about the Chinook digital music store database.

## Files
- `00_database_overview.md` — domain and system overview
- `01_schema_catalog.md` — all tables and their purpose
- `02_relationships_and_joins.md` — foreign-key relationships and join paths
- `03_business_rules.md` — interpretation rules for common questions
- `04_sql_query_patterns.md` — example SQL patterns
- `tables/*.md` — one focused document per database table

## Important design rule
Use these Markdown documents to retrieve **schema knowledge, terminology, relationships, and SQL guidance**. Use PostgreSQL to retrieve changing or exact business facts such as customer names, track lists, invoice totals, revenue, and counts. Do not treat this Markdown corpus as a replacement for the live database.

## Suggested RAG metadata
Attach metadata such as:
- `source`: file path
- `document_type`: `overview`, `schema`, `relationship`, `business_rule`, `sql_example`, or `table`
- `table`: table name when applicable
- `database`: `Chinook`
- `dialect`: `PostgreSQL`

## Suggested chunking
Keep each table document intact where possible. For larger documents, split by Markdown heading and preserve heading paths as metadata. Avoid splitting a column definition from its description or a relationship from its join condition.

## Database source
The corpus describes the Chinook sample database from https://github.com/lerocha/chinook-database. Verify column types and constraints against the PostgreSQL schema actually installed in your environment before using generated SQL in production.
