
import json

from sqlalchemy import inspect

from src.config import DATABASE_SCHEMA


class SchemaInspector:

    def __init__(
        self,
        engine,
        schema=DATABASE_SCHEMA,
        allowed_tables=None
    ):

        self.engine = engine

        self.schema = schema

        self.allowed_tables = (
            set(allowed_tables)
            if allowed_tables is not None
            else None
        )

    # =========================================
    # GET AVAILABLE TABLES
    # =========================================

    def get_tables(self, inspector=None):

        if inspector is None:
            inspector = inspect(self.engine)

        tables = inspector.get_table_names(
            schema=self.schema
        )

        # Apply table-level access restrictions
        if self.allowed_tables is not None:

            tables = [
                table
                for table in tables
                if table in self.allowed_tables
            ]

        return tables

    # =========================================
    # GET INDIVIDUAL TABLE SCHEMA
    # =========================================

    def get_table_schema(
        self,
        table_name,
        inspector=None,
        available_tables=None
    ):

        if inspector is None:

            inspector = inspect(self.engine)

        if available_tables is None:

            available_tables = set(
                self.get_tables(inspector)
            )

        if table_name not in available_tables:

            raise ValueError(
                f"Unknown or unauthorized table: "
                f"{table_name}"
            )

        # -------------------------------------
        # Get columns
        # -------------------------------------

        columns = inspector.get_columns(
            table_name,
            schema=self.schema
        )

        # -------------------------------------
        # Get primary keys
        # -------------------------------------

        primary_key = inspector.get_pk_constraint(
            table_name,
            schema=self.schema
        )

        # -------------------------------------
        # Get foreign keys
        # -------------------------------------

        foreign_keys = inspector.get_foreign_keys(
            table_name,
            schema=self.schema
        )

        # -------------------------------------
        # Get unique constraints
        # -------------------------------------

        unique_constraints = (
            inspector.get_unique_constraints(
                table_name,
                schema=self.schema
            )
        )

        relationships = []

        for foreign_key in foreign_keys:

            target_table = foreign_key[
                "referred_table"
            ]

            target_schema = (
                foreign_key.get("referred_schema")
                or self.schema
            )

            # Only include permitted relationships
            if target_table not in available_tables:
                continue

            # Restrict relationships to current schema
            if target_schema != self.schema:
                continue

            relationships.append({

                "from_table": table_name,

                "from_columns": foreign_key[
                    "constrained_columns"
                ],

                "to_table": target_table,

                "to_columns": foreign_key[
                    "referred_columns"
                ],

                "to_schema": target_schema
            })

        return {

            "columns": {

                column["name"]: {

                    "type": str(column["type"]),

                    "nullable": column["nullable"]

                }

                for column in columns
            },

            "primary_key": (
                primary_key.get(
                    "constrained_columns"
                ) or []
            ),

            "foreign_keys": relationships,

            "unique_constraints": [

                {
                    "name": constraint.get("name"),

                    "columns": (
                        constraint.get("column_names")
                        or []
                    )
                }

                for constraint in unique_constraints
            ]
        }

    # =========================================
    # GET COMPLETE LIVE DATABASE SCHEMA
    # =========================================

    def get_schema(self):

        print("\nInspecting live PostgreSQL schema...")

        with self.engine.connect() as connection:

            inspector = inspect(connection)

            tables = self.get_tables(inspector)

            available_tables = set(tables)

            if not tables:

                raise ValueError(
                    f"No permitted tables found in "
                    f"schema '{self.schema}'"
                )

            database_schema = {}

            for table_name in tables:

                database_schema[table_name] = (
                    self.get_table_schema(

                        table_name=table_name,

                        inspector=inspector,

                        available_tables=available_tables
                    )
                )

        print(
            f"Schema inspected successfully: "
            f"{self.schema}"
        )

        print(
            f"Total tables: {len(database_schema)}"
        )

        return {

            "dialect": self.engine.dialect.name,

            "schema": self.schema,

            "tables": database_schema
        }

    # =========================================
    # GET ALL FOREIGN KEY RELATIONSHIPS
    # =========================================

    def get_relationships(self, schema=None):

        if schema is None:

            schema = self.get_schema()

        relationships = []

        for table in schema["tables"].values():

            relationships.extend(
                table["foreign_keys"]
            )

        return relationships


# =============================================
# INDEPENDENT TESTING
# =============================================

if __name__ == "__main__":

    from src.database.connection import (
        DatabaseConnection
    )

    database = DatabaseConnection()

    try:

        inspector = SchemaInspector(
            engine=database.get_engine()
        )

        schema = inspector.get_schema()

        print("\n========== LIVE SCHEMA ==========")

        print(
            json.dumps(
                schema,
                indent=2,
                default=str
            )
        )

        print("\n========== RELATIONSHIPS ==========")

        print(
            json.dumps(
                inspector.get_relationships(schema),
                indent=2
            )
        )

    finally:

        database.close()
