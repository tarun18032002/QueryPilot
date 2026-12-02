
import json

import math

import time

from collections import Counter

from decimal import Decimal, ROUND_HALF_UP

from pathlib import Path

from statistics import mean

from uuid import uuid4

from src.workflow.graph import (
    QueryPilotWorkflow
)

from src.database.sql_executor import SQLExecutor

from src.config import MAX_RESULT_ROWS


def calculate_retrieval_metrics(
    expected_tables,
    retrieved_tables
):

    expected = set(expected_tables)

    retrieved = set(retrieved_tables)

    relevant = expected.intersection(
        retrieved
    )

    precision = (

        len(relevant) / len(retrieved)

        if retrieved else 0.0
    )

    recall = (

        len(relevant) / len(expected)

        if expected else 0.0
    )

    return precision, recall


def normalize_value(value):

    if value is None:
        return None

    if isinstance(value, bool):
        return value

    try:

        number = Decimal(str(value))

        if number.is_finite():

            return number.quantize(
                Decimal("0.0001"),
                rounding=ROUND_HALF_UP
            )

    except Exception:

        pass

    return str(value)


def normalize_rows(rows):

    return [

        tuple(
            normalize_value(value)
            for value in row
        )

        for row in rows
    ]


def compare_results(
    generated_rows,
    expected_rows,
    ordered=False
):

    generated = normalize_rows(
        generated_rows
    )

    expected = normalize_rows(
        expected_rows
    )

    if ordered:

        return generated == expected

    # Counter preserves duplicate-row counts
    return Counter(generated) == Counter(expected)


def execute_reference_sql(
    engine,
    trusted_sql
):

    # Only run manually reviewed reference queries
    # from your own trusted evaluation dataset.
    # Never put user or LLM-generated SQL here.

    with engine.connect() as connection:

        result = connection.exec_driver_sql(
            trusted_sql
        )

        rows = result.fetchmany(
            MAX_RESULT_ROWS + 1
        )

        if len(rows) > MAX_RESULT_ROWS:

            raise ValueError(
                "Reference result exceeds evaluation cap"
            )

        return [

            [
                SQLExecutor.serialize_value(value)
                for value in row
            ]

            for row in rows
        ]


def percentile(values, fraction):

    values = sorted(values)

    index = max(
        0,
        math.ceil(len(values) * fraction) - 1
    )

    return values[index]


def main():

    workflow = QueryPilotWorkflow(

        retrieval_actions={

            "retrieve",

            "retrieve_schema",

            "knowledge_retrieval",

            "agent_2"
        }
    )

    cases = json.loads(

        Path(
            "evaluation/questions.json"
        ).read_text(
            encoding="utf-8"
        )
    )

    results = []

    try:

        for case in cases:

            start_time = time.perf_counter()

            # Independent memory thread for each test
            result = workflow.run(

                user_query=case["question"],

                thread_id=str(uuid4())
            )

            latency = (
                time.perf_counter() - start_time
            )

            retrieved_tables = {

                document["metadata"].get(
                    "table_name"
                )

                for document in result.get(
                    "retrieved_documents", []
                )

                if document["metadata"].get(
                    "table_name"
                )
            }

            precision, recall = (
                calculate_retrieval_metrics(

                    case["expected_tables"],

                    retrieved_tables
                )
            )

            execution_correct = False

            if result.get("status") == "completed":

                try:

                    expected_rows = execute_reference_sql(

                        workflow.database.get_engine(),

                        case["expected_sql"]
                    )

                    execution_correct = compare_results(

                        generated_rows=result[
                            "sql_result"
                        ]["rows"],

                        expected_rows=expected_rows,

                        ordered=case.get(
                            "ordered", False
                        )
                    )

                except Exception:

                    execution_correct = False

            report = {

                "id": case["id"],

                "question": case["question"],

                "precision": precision,

                "recall": recall,

                "execution_correct": execution_correct,

                "latency": latency,

                "status": result.get("status"),

                "timings": result.get("timings", {})
            }

            results.append(report)

            print(json.dumps(report, indent=2))

    finally:

        workflow.database.close()

    if not results:

        print("No evaluation cases found")

        return

    latencies = [
        result["latency"]
        for result in results
    ]

    summary = {

        "total_questions": len(results),

        "average_table_precision": mean(

            result["precision"]
            for result in results
        ),

        "average_table_recall": mean(

            result["recall"]
            for result in results
        ),

        "execution_accuracy": mean(

            result["execution_correct"]
            for result in results
        ),

        "p50_latency": percentile(
            latencies, 0.50
        ),

        "p95_latency": percentile(
            latencies, 0.95
        ),

        "failure_rate": mean(

            result["status"] != "completed"

            for result in results
        )
    }

    print("\n--- EVALUATION SUMMARY ---")

    print(json.dumps(summary, indent=2))

    Path(
        "evaluation/results.json"
    ).write_text(

        json.dumps({

            "summary": summary,

            "results": results

        }, indent=2),

        encoding="utf-8"
    )


if __name__ == "__main__":

    main()
