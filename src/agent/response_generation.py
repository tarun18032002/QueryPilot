
class ResponseGenerationAgent:

    @staticmethod
    def escape_cell(value):

        if value is None:
            return "NULL"

        return (
            str(value)
            .replace("|", "\\|")
            .replace("\n", " ")
            .replace("\r", " ")
        )

    def build_markdown_table(
        self,
        columns,
        rows
    ):

        header = (
            "| "
            + " | ".join(
                self.escape_cell(column)
                for column in columns
            )
            + " |"
        )

        separator = (
            "| "
            + " | ".join(
                "---" for _ in columns
            )
            + " |"
        )

        body = []

        for row in rows:

            body.append(

                "| "

                + " | ".join(
                    self.escape_cell(value)
                    for value in row
                )

                + " |"
            )

        return "\n".join(
            [header, separator] + body
        )

    def run(
        self,
        user_query,
        sql_result
    ):

        if sql_result["status"] != "success":

            return {

                "answer": (
                    "The database query could not "
                    "be completed successfully."
                ),

                "table": None,

                "row_count": 0
            }

        columns = sql_result["columns"]

        rows = sql_result["rows"]

        row_count = sql_result["row_count"]

        if not rows:

            return {

                "answer": (
                    "No records matched your query."
                ),

                "table": None,

                "row_count": 0
            }

        # Handle scalar results such as COUNT or SUM
        if len(columns) == 1 and len(rows) == 1:

            value = rows[0][0]

            return {

                "answer": (
                    f"The result is "
                    f"{self.escape_cell(value)}."
                ),

                "table": None,

                "row_count": 1
            }

        table = self.build_markdown_table(

            columns=columns,

            rows=rows
        )

        answer = (
            f"Your query returned {row_count} records."
        )

        if sql_result.get("row_cap_reached"):

            answer += (
                " The configured result limit was reached."
            )

        return {

            "answer": answer,

            "table": table,

            "row_count": row_count,

            "columns": columns,

            "rows": rows
        }
