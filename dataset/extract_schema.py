
import os
import psycopg2
from pathlib import Path

# PostgreSQL connection
DB_CONFIG = {
    "host": "localhost",
    "database": "chinook",
    "user": "admin",
    "password": os.getenv("DB_PASSWORD"),
    "port": 5432
}

OUTPUT_DIR = Path("chinook_rag/schema")
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

QUERY = """
SELECT
    cls.relname AS table_name,
    att.attname AS column_name,
    format_type(att.atttypid, att.atttypmod) AS data_type,

    CASE
        WHEN att.attnotnull THEN 'NO'
        ELSE 'YES'
    END AS is_nullable,

    pg_get_expr(def.adbin, def.adrelid) AS column_default,

    EXISTS (
        SELECT 1
        FROM pg_constraint pk
        WHERE pk.conrelid = cls.oid
          AND pk.contype = 'p'
          AND att.attnum = ANY(pk.conkey)
    ) AS is_primary_key,

    (
        SELECT string_agg(
            format('%I.%I.%I',
                ref_ns.nspname,
                ref_cls.relname,
                ref_att.attname
            ), ', '
        )
        FROM pg_constraint fk
        JOIN LATERAL unnest(fk.conkey)
            WITH ORDINALITY AS src(attnum, ord) ON TRUE
        JOIN LATERAL unnest(fk.confkey)
            WITH ORDINALITY AS dst(attnum, ord)
            ON dst.ord = src.ord
        JOIN pg_class ref_cls
            ON ref_cls.oid = fk.confrelid
        JOIN pg_namespace ref_ns
            ON ref_ns.oid = ref_cls.relnamespace
        JOIN pg_attribute ref_att
            ON ref_att.attrelid = ref_cls.oid
           AND ref_att.attnum = dst.attnum
        WHERE fk.conrelid = cls.oid
          AND fk.contype = 'f'
          AND src.attnum = att.attnum
    ) AS foreign_key,

    col_description(cls.oid, att.attnum) AS description,
    obj_description(cls.oid, 'pg_class') AS table_description

FROM pg_class cls
JOIN pg_namespace ns
    ON ns.oid = cls.relnamespace
JOIN pg_attribute att
    ON att.attrelid = cls.oid
LEFT JOIN pg_attrdef def
    ON def.adrelid = cls.oid
   AND def.adnum = att.attnum

WHERE ns.nspname = 'public'
  AND cls.relkind IN ('r', 'p')
  AND att.attnum > 0
  AND NOT att.attisdropped

ORDER BY cls.relname, att.attnum;
"""


def generate_markdown(table_name, columns):
    table_description = columns[0][8] or "No description available."

    content = f"""# Table: {table_name}

## Description
{table_description}

## Columns

| Column | Data Type | Nullable | Primary Key | Foreign Key | Description |
|---|---|---|---|---|---|
"""

    for col in columns:
        (
            _, column_name, data_type, nullable,
            default, is_pk, foreign_key,
            description, _
        ) = col

        pk = "YES" if is_pk else "NO"
        fk = foreign_key or "NO"
        desc = description or "No description"

        content += (
            f"| {column_name} | {data_type} | {nullable} "
            f"| {pk} | {fk} | {desc} |\n"
        )

        if default:
            content += f"\nDefault value for `{column_name}`: `{default}`\n"

    content += "\n## Relationships\n\n"

    relationships = [
        (col[1], col[6])
        for col in columns if col[6]
    ]

    if relationships:
        for column, reference in relationships:
            content += f"- `{column}` references `{reference}`\n"
    else:
        content += "No foreign key relationships.\n"

    return content


def main():
    connection = None

    try:
        connection = psycopg2.connect(**DB_CONFIG)
        cursor = connection.cursor()

        cursor.execute(QUERY)
        rows = cursor.fetchall()

        tables = {}

        for row in rows:
            table_name = row[0]
            tables.setdefault(table_name, []).append(row)

        for table_name, columns in tables.items():
            file_path = OUTPUT_DIR / f"{table_name}.md"

            markdown = generate_markdown(table_name, columns)

            file_path.write_text(markdown, encoding="utf-8")

            print(f"Generated: {file_path}")

        print(f"\nSuccessfully generated {len(tables)} table documents.")

    except Exception as error:
        print(f"Error: {error}")

    finally:
        if connection:
            connection.close()


if __name__ == "__main__":
    main()
