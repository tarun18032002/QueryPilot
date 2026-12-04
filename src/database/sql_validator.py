
import sqlglot

from sqlglot import exp

from sqlglot.optimizer.qualify import qualify

from src.config import MAX_RESULT_ROWS


class SQLValidator:

    ALLOWED_FUNCTIONS = {

        "COUNT",
        "SUM",
        "AVG",
        "MIN",
        "MAX",
        "ROUND",
        "COALESCE",
        "ABS",
        "LOWER",
        "UPPER",
        "LENGTH"
        "CASE",
        "IF"
    }

    def __init__(
        self,
        max_rows=MAX_RESULT_ROWS
    ):

        self.max_rows = max_rows

        if self.max_rows <= 0:
            raise ValueError("Invalid maximum row count")

    @staticmethod
    def dialect_name(dialect):

        if dialect == "postgresql":
            return "postgres"

        return dialect

    def _validate_structure(self, tree):

        if not isinstance(tree, exp.Select):

            raise ValueError(
                "Only SELECT statements are allowed"
            )

        forbidden_nodes = {

            "insert",
            "update",
            "delete",
            "drop",
            "create",
            "alter",
            "command",
            "merge",
            "into",
            "lock",
            "subquery",
            "cte",
            "union",
            "intersect",
            "except",
            "parameter",
            "placeholder",
            "offset",
            "window",
            "unnest",
            "lateral",
            "fetch",
            "hint"
        }

        for node in tree.walk():

            if node.key in forbidden_nodes:

                raise ValueError(
                    f"Unsupported SQL expression: "
                    f"{node.key}"
                )

            if isinstance(node, exp.Func):

                function_name = (
                    node.name
                    if isinstance(node, exp.Anonymous)
                    else node.sql_name()
                ).upper()

                if function_name not in self.ALLOWED_FUNCTIONS:

                    raise ValueError(
                        f"Function is not allowed: "
                        f"{function_name}"
                    )

            if isinstance(node, exp.Star):

                # Permit COUNT(*) but reject SELECT *
                if not isinstance(
                    node.parent,
                    exp.Count
                ):

                    raise ValueError(
                        "Wildcard column selection "
                        "is not allowed"
                    )

        selects = list(
            tree.find_all(exp.Select)
        )

        if len(selects) != 1:

            raise ValueError(
                "Nested SELECT statements are not allowed"
            )

    def _validate_tables(
        self,
        tree,
        allowed_tables
    ):

        aliases = {}

        for table in tree.find_all(exp.Table):

            if not isinstance(
                table.this,
                exp.Identifier
            ):

                raise ValueError(
                    "Table-valued functions are not allowed"
                )

            if table.db or table.catalog:

                raise ValueError(
                    "Explicit schema or catalog "
                    "references are not supported"
                )

            table_name = table.name

            if table_name not in allowed_tables:

                raise ValueError(
                    f"Unverified table: {table_name}"
                )

            alias = table.alias_or_name

            if alias in aliases:

                raise ValueError(
                    f"Duplicate table alias: {alias}"
                )

            aliases[alias] = table_name

        if not aliases:

            raise ValueError(
                "No verified table was referenced"
            )

        return aliases

    def _validate_columns(
        self,
        tree,
        schema,
        dialect
    ):

        # Validate column resolution and ambiguous columns
        qualify(

            tree.copy(),

            dialect=dialect,

            schema=schema,

            expand_stars=False,

            allow_partial_qualification=False,

            validate_qualify_columns=True
        )

    def _validate_joins(
        self,
        tree,
        aliases,
        query_plan
    ):

        allowed_joins = []

        for join in query_plan["joins"]:

            left_table = join["left_table"]

            right_table = join["right_table"]

            allowed_joins.append({

                "left_table": left_table,

                "right_table": right_table,

                "join_type": join[
                    "join_type"
                ].upper(),

                "pairs": set(zip(

                    join["left_columns"],

                    join["right_columns"]
                ))
            })

        from_clause = tree.args.get("from_")

        if from_clause is None:

            from_clause = tree.args.get("from")

        if (
            from_clause is None
            or not isinstance(
                from_clause.this,
                exp.Table
            )
        ):

            raise ValueError(
                "Expected a physical source table"
            )

        joined_aliases = {
            from_clause.this.alias_or_name
        }

        used_joins = []

        for join in tree.find_all(exp.Join):

            if not isinstance(join.this, exp.Table):

                raise ValueError(
                    "Unsupported JOIN source"
                )

            if join.args.get("method"):

                raise ValueError(
                    "NATURAL JOIN is not allowed"
                )

            side = (
                join.args.get("side") or ""
            ).upper()

            kind = (
                join.args.get("kind") or ""
            ).upper()

            if side not in {"", "LEFT"}:

                raise ValueError(
                    "Unsupported JOIN side"
                )

            if kind not in {"", "INNER", "OUTER"}:

                raise ValueError(
                    "Unsupported JOIN type"
                )

            join_type = (
                "LEFT" if side == "LEFT"
                else "INNER"
            )

            on_expression = join.args.get("on")

            if on_expression is None:

                raise ValueError(
                    "JOIN must have an ON condition"
                )

            target_alias = join.this.alias_or_name

            target_table = aliases[target_alias]

            # Split a composite ON condition by AND
            def split_conditions(expression):

                if isinstance(expression, exp.Paren):

                    return split_conditions(
                        expression.this
                    )

                if isinstance(expression, exp.And):

                    return (
                        split_conditions(expression.this)
                        + split_conditions(expression.expression)
                    )

                return [expression]

            pairs_by_source = {}

            for condition in split_conditions(
                on_expression
            ):

                if not isinstance(condition, exp.EQ):

                    raise ValueError(
                        "Only verified equality joins "
                        "are allowed"
                    )

                left = condition.this

                right = condition.expression

                if not (
                    isinstance(left, exp.Column)
                    and isinstance(right, exp.Column)
                ):

                    raise ValueError(
                        "JOIN conditions must compare columns"
                    )

                if left.table == target_alias:

                    left, right = right, left

                if (
                    right.table != target_alias
                    or left.table not in joined_aliases
                ):

                    raise ValueError(
                        "JOIN must connect to an "
                        "existing source table"
                    )

                pairs_by_source.setdefault(
                    left.table, set()
                ).add((left.name, right.name))

            # Require one verified relationship per JOIN
            if len(pairs_by_source) != 1:

                raise ValueError(
                    "JOIN must match one verified "
                    "foreign-key relationship"
                )

            source_alias, pairs = next(
                iter(pairs_by_source.items())
            )

            source_table = aliases[source_alias]

            matched = False

            for allowed in allowed_joins:

                if allowed["join_type"] != join_type:
                    continue

                forward = (

                    allowed["left_table"] == source_table

                    and allowed["right_table"] == target_table

                    and allowed["pairs"] == pairs
                )

                reverse = (

                    join_type == "INNER"

                    and allowed["right_table"] == source_table

                    and allowed["left_table"] == target_table

                    and {
                        (right, left)
                        for left, right in allowed["pairs"]
                    } == pairs
                )

                if forward or reverse:

                    matched = True

                    used_joins.append(allowed)

                    break

            if not matched:

                raise ValueError(
                    f"Unverified JOIN: "
                    f"{source_table} -> {target_table}"
                )

            joined_aliases.add(target_alias)

        if len(used_joins) != len(allowed_joins):

            raise ValueError(
                "SQL does not contain all planned joins"
            )

    def _apply_limit(
        self,
        tree,
        planned_limit=None
    ):

        row_limit = self.max_rows

        if planned_limit is not None:

            row_limit = min(
                row_limit,
                planned_limit
            )

        limit_node = tree.args.get("limit")

        if limit_node is not None:

            value = limit_node.expression

            if not (
                isinstance(value, exp.Literal)
                and value.is_int
            ):

                raise ValueError(
                    "LIMIT must be an integer literal"
                )

            existing_limit = int(value.this)

            if existing_limit <= 0:

                raise ValueError("Invalid LIMIT")

            row_limit = min(
                row_limit,
                existing_limit
            )

        tree.set(

            "limit",

            exp.Limit(
                expression=exp.Literal.number(
                    row_limit
                )
            )
        )

        return tree

    def validate(
        self,
        sql,
        query_plan,
        live_schema
    ):

        try:

            if not query_plan["is_sufficient"]:

                raise ValueError(
                    "Query plan is not verified"
                )

            dialect = self.dialect_name(
                live_schema["dialect"]
            )

            statements = sqlglot.parse(
                sql,
                read=dialect
            )

            if (
                len(statements) != 1
                or statements[0] is None
            ):

                raise ValueError(
                    "Exactly one SQL statement is allowed"
                )

            tree = statements[0]

            self._validate_structure(tree)

            allowed_tables = {

                table: live_schema["tables"][table]

                for table in query_plan["tables"]
            }

            aliases = self._validate_tables(
                tree,
                allowed_tables
            )

            if set(aliases.values()) != set(
                allowed_tables
            ):

                raise ValueError(
                    "SQL does not use all planned tables"
                )

            schema_mapping = {

                table_name: {

                    name: column["type"]

                    for name, column in table[
                        "columns"
                    ].items()
                }

                for table_name, table in (
                    allowed_tables.items()
                )
            }

            self._validate_columns(
                tree=tree,
                schema=schema_mapping,
                dialect=dialect
            )

            self._validate_joins(
                tree=tree,
                aliases=aliases,
                query_plan=query_plan
            )

            tree = self._apply_limit(
                tree,
                query_plan.get("limit")
            )

            validated_sql = tree.sql(
                dialect=dialect
            )

            return {

                "is_valid": True,

                "sql": validated_sql,

                "errors": []
            }

        except Exception as error:

            return {

                "is_valid": False,

                "sql": None,

                "errors": [str(error)]
            }
