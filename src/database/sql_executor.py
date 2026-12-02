
import time

from datetime import date, datetime

from decimal import Decimal

from src.config import MAX_RESULT_ROWS


class SQLExecutor:

    def __init__(
        self,
        engine,
        validator,
        max_rows=MAX_RESULT_ROWS
    ):

        self.engine = engine

        self.validator = validator

        self.max_rows = max_rows

    @staticmethod
    def serialize_value(value):

        if isinstance(value, Decimal):

            return str(value)

        if isinstance(value, (datetime, date)):

            return value.isoformat()

        if isinstance(value, bytes):

            return "[Binary data omitted]"

        if value is None or isinstance(
            value,
            (str, int, float, bool)
        ):

            return value

        return str(value)

    # -----------------------------------------
    # EXECUTE VALIDATED SQL
    # -----------------------------------------

    def execute(
        self,
        sql,
        query_plan,
        live_schema
    ):

        start_time = time.perf_counter()

        # Validate immediately before execution
        validation = self.validator.validate(

            sql=sql,

            query_plan=query_plan,

            live_schema=live_schema
        )

        if not validation["is_valid"]:

            return {

                "status": "validation_error",

                "errors": validation["errors"],

                "columns": [],

                "rows": [],

                "row_count": 0
            }

        validated_sql = validation["sql"]

        try:

            with self.engine.connect() as connection:

                with connection.begin():

                    connection.exec_driver_sql(
                        "SET TRANSACTION READ ONLY"
                    )

                    result = connection.exec_driver_sql(
                        validated_sql
                    )

                    try:

                        columns = list(result.keys())

                        records = result.fetchmany(
                            self.max_rows
                        )

                        rows = [

                            [
                                self.serialize_value(value)

                                for value in record
                            ]

                            for record in records
                        ]

                    finally:

                        result.close()

            return {

                "status": "success",

                "columns": columns,

                "rows": rows,

                "row_count": len(rows),

                "row_cap_reached": (
                    len(rows) == self.max_rows
                ),

                "execution_time": (
                    time.perf_counter() - start_time
                )
            }

        except Exception as error:

            return {

                "status": "execution_error",

                "error_type": type(error).__name__,

                "columns": [],

                "rows": [],

                "row_count": 0,

                "execution_time": (
                    time.perf_counter() - start_time
                )
            }
