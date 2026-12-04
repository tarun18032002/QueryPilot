
from dotenv import load_dotenv

load_dotenv(".env")

import json
import time
import logging

from uuid import uuid4

from src.workflow.graph import QueryPilotWorkflow

from src.utils.token_usage import (
    empty_usage_summary,
    add_usage_summaries,
    format_usage_lines,
)


# ==================================================
# APPLICATION CONFIGURATION
# ==================================================

DEBUG = True

SHOW_RETRIEVED_DOCUMENTS = False

SHOW_LIVE_SCHEMA = False


# ==================================================
# LOGGING CONFIGURATION
# ==================================================

logging.getLogger("httpx").setLevel(logging.WARNING)
logging.getLogger("httpx2").setLevel(logging.WARNING)
logging.getLogger("httpcore").setLevel(logging.WARNING)
logging.getLogger("huggingface_hub").setLevel(logging.WARNING)


# ==================================================
# ALLOWED POSTGRESQL TABLES
# ==================================================

ALLOWED_TABLES = {

    "artist",
    "album",
    "track",
    "genre",
    "media_type",
    "playlist",
    "playlist_track",
    "customer",
    "employee",
    "invoice",
    "invoice_line"
}


# ==================================================
# HELPER FUNCTIONS
# ==================================================

def print_section(title):

    print(f"\n{'=' * 15} {title} {'=' * 15}")


def print_json(title, data):

    print_section(title)

    print(
        json.dumps(
            data,
            indent=2,
            ensure_ascii=False,
            default=str
        )
    )


# ==================================================
# DISPLAY AGENT 1
# ==================================================

def display_supervisor(result):

    supervisor_output = result.get(
        "supervisor_output", {}
    )

    if supervisor_output:

        print_json(
            "AGENT 1 - SUPERVISOR",
            supervisor_output
        )


# ==================================================
# DISPLAY AGENT 2
# ==================================================

def display_retrieval(result):

    print_section(
        "AGENT 2 - KNOWLEDGE RETRIEVAL"
    )

    queries = result.get(
        "attempted_queries", []
    )

    documents = result.get(
        "retrieved_documents", []
    )

    print("\nSearch queries:")

    for index, query in enumerate(
        queries,
        start=1
    ):

        print(f"{index}. {query}")

    print(
        f"\nTotal retrieved documents: "
        f"{len(documents)}"
    )

    retrieved_tables = {

        document.get(
            "metadata", {}
        ).get("table_name")

        for document in documents
    }

    print("\nRetrieved tables:")

    for table in sorted(
        table
        for table in retrieved_tables
        if table
    ):

        print(f"- {table}")

    # Display complete documents only when enabled
    if SHOW_RETRIEVED_DOCUMENTS:

        for index, document in enumerate(
            documents,
            start=1
        ):

            print_json(
                f"DOCUMENT {index}",
                document
            )


# ==================================================
# DISPLAY LIVE POSTGRESQL SCHEMA
# ==================================================

def display_live_schema(result):

    schema = result.get(
        "live_schema", {}
    )

    if not schema:
        return

    print_section(
        "LIVE POSTGRESQL SCHEMA"
    )

    print(
        "Dialect:",
        schema.get("dialect")
    )

    print(
        "Schema:",
        schema.get("schema")
    )

    tables = schema.get(
        "tables", {}
    )

    print(
        "Total available tables:",
        len(tables)
    )

    for table_name in sorted(tables):

        print(f"- {table_name}")

    if SHOW_LIVE_SCHEMA:

        print_json(
            "COMPLETE DATABASE SCHEMA",
            schema
        )


# ==================================================
# DISPLAY AGENT 3
# ==================================================

def display_query_plan(result):

    query_plan = result.get(
        "query_plan", {}
    )

    if not query_plan:
        return

    print_json(
        "AGENT 3 - VERIFIED QUERY PLAN",
        query_plan
    )

    print(
        "\nContext sufficient:",
        result.get("is_sufficient", False)
    )

    print(
        "Retrieval retries:",
        result.get("retrieval_retry_count", 0)
    )

    missing_information = result.get(
        "missing_information", []
    )

    if missing_information:

        print_json(
            "MISSING INFORMATION",
            missing_information
        )


# ==================================================
# DISPLAY AGENT 4
# ==================================================

def display_generated_sql(result):

    generated_sql = result.get(
        "generated_sql"
    )

    if not generated_sql:
        return

    print_section(
        "AGENT 4 - SQL GENERATION"
    )

    print(generated_sql)

    explanation = result.get(
        "sql_explanation"
    )

    if explanation:

        print("\nExplanation:")

        print(explanation)


# ==================================================
# DISPLAY AGENT 5
# ==================================================

def display_sql_validation(result):

    if not result.get("generated_sql"):
        return

    print_section(
        "AGENT 5 - SQL VALIDATION"
    )

    is_valid = result.get(
        "sql_is_valid",
        False
    )

    print("SQL valid:", is_valid)

    errors = result.get(
        "validation_errors", []
    )

    if errors:

        print("\nValidation errors:")

        for error in errors:

            print(f"- {error}")

    validated_sql = result.get(
        "validated_sql"
    )

    if validated_sql:

        print("\nValidated SQL:")

        print(validated_sql)


# ==================================================
# DISPLAY POSTGRESQL EXECUTION
# ==================================================

def display_execution_result(result):

    sql_result = result.get(
        "sql_result", {}
    )

    if not sql_result:
        return

    print_json(
        "POSTGRESQL EXECUTION RESULT",
        sql_result
    )


# ==================================================
# DISPLAY FINAL RESPONSE
# ==================================================

def display_final_response(result):

    print_section(
        "FINAL ANSWER"
    )

    print(
        result.get(
            "answer",
            "No answer was generated."
        )
    )

    response_table = result.get(
        "response_table"
    )

    if response_table:

        print()

        print(response_table)


# ==================================================
# DISPLAY ERRORS
# ==================================================

def display_errors(result):

    error = result.get("error")

    validation_errors = result.get(
        "validation_errors", []
    )

    sql_result = result.get(
        "sql_result", {}
    )

    execution_error = (

        sql_result.get("error")

        or sql_result.get("error_type")
    )

    if not (
        error
        or validation_errors
        or execution_error
    ):
        return

    print_section(
        "ERROR DETAILS"
    )

    if error:

        print("Workflow error:")

        print(error)

    if validation_errors:

        print("\nSQL validation errors:")

        for item in validation_errors:

            print(f"- {item}")

    if execution_error:

        print("\nPostgreSQL execution error:")

        print(execution_error)


# ==================================================
# DISPLAY PERFORMANCE
# ==================================================

def display_performance(
    result,
    total_latency
):

    print_section("STATUS")

    print(
        result.get("status", "unknown")
    )

    print_section("LATENCY")

    timings = result.get(
        "timings", {}
    )

    for node, duration in timings.items():

        print(
            f"{node:<25}: "
            f"{duration:.3f}s"
        )

    print("-" * 40)

    print(
        f"{'Total latency':<25}: "
        f"{total_latency:.3f}s"
    )


# ==================================================
# DISPLAY TOKEN USAGE / COST
# ==================================================

def collect_clarifications(
    workflow,
    thread_id,
    result
):

    """Pause for a direct supervisor question and resume the same turn.

    Returns the finished result and how long the user spent typing,
    so latency does not include that wait.
    """

    waited = 0.0

    while True:

        question = workflow.pending_clarification(
            thread_id
        )

        if not question:

            return result, waited

        print_section(
            "SUPERVISOR CLARIFICATION"
        )

        print(question)

        print(
            "\nAnswer in a short reply, "
            "or type skip to cancel."
        )

        wait_start = time.perf_counter()

        try:

            reply = input(
                "\nYour answer: "
            ).strip()

        except EOFError:

            reply = "skip"

        finally:

            waited += (
                time.perf_counter() - wait_start
            )

        if not reply:

            print(
                "Please answer the question, "
                "or type skip."
            )

            continue

        if reply.lower() in {"skip", "cancel"}:

            print(
                "\nCancelled. "
                "Ask the question again when you are ready."
            )

            result = workflow.resume(
                thread_id=thread_id,
                reply=""
            )

            return result, waited

        print(
            "\nContinuing with that clarification..."
        )

        result = workflow.resume(
            thread_id=thread_id,
            reply=reply
        )


def display_token_usage(
    turn_usage,
    conversation_usage
):

    for line in format_usage_lines(
        turn_usage,
        title="THIS TURN — TOKENS & COST",
    ):
        print(line)

    for line in format_usage_lines(
        conversation_usage,
        title="CONVERSATION TOTAL — TOKENS & COST",
    ):
        print(line)


# ==================================================
# MAIN APPLICATION
# ==================================================

def main():

    workflow = None

    try:

        print("\n========================================")

        print("             QueryPilot AI")

        print("========================================")

        print("Database: PostgreSQL")

        print("Mode: Complete SQL pipeline")

        print("\nInitializing workflow...")

        # ------------------------------------------
        # Initialize complete QueryPilot workflow
        # ------------------------------------------

        workflow = QueryPilotWorkflow(

            retrieval_only=False,

            retrieval_actions={

                "RETRIEVE_CONTEXT",

                "KNOWLEDGE_RETRIEVAL"
            },

            allowed_tables=ALLOWED_TABLES
        )

        # Unique conversation session
        thread_id = str(uuid4())

        # Accumulate LLM tokens/cost across the session
        conversation_usage = empty_usage_summary()

        print("\nWorkflow initialized successfully.")

        print("\nAvailable commands:")

        print("  exit  - Close application")

        print("  reset - Start new conversation")

        print("  usage - Show conversation token usage")

        print("  graph - Display LangGraph diagram")

        print(
            "\nIf a request is ambiguous, "
            "QueryPilot asks you directly before running SQL."
        )

        # ------------------------------------------
        # Conversation loop
        # ------------------------------------------

        while True:

            question = input(
                "\nAsk a question: "
            ).strip()

            if not question:

                continue

            # Exit application
            if question.lower() in {

                "exit",

                "quit"
            }:

                print("\nClosing QueryPilot...")

                for line in format_usage_lines(
                    conversation_usage,
                    title=(
                        "SESSION TOTAL — "
                        "TOKENS & COST"
                    ),
                ):
                    print(line)

                break

            # Reset conversation memory
            if question.lower() == "reset":

                thread_id = str(uuid4())

                conversation_usage = empty_usage_summary()

                print("\nNew conversation started.")

                print("Token usage counters reset.")

                continue

            # Show conversation token usage / cost
            if question.lower() == "usage":

                for line in format_usage_lines(
                    conversation_usage,
                    title=(
                        "CONVERSATION TOTAL — "
                        "TOKENS & COST"
                    ),
                ):
                    print(line)

                continue

            # Display graph
            if question.lower() == "graph":

                print(
                    workflow.graph
                    .get_graph()
                    .draw_mermaid()
                )

                continue

            # --------------------------------------
            # Execute full workflow
            # --------------------------------------

            start_time = time.perf_counter()

            try:

                result = workflow.run(

                    user_query=question,

                    thread_id=thread_id,

                    timezone_name="Asia/Kolkata"
                )

                result, clarification_wait = (
                    collect_clarifications(

                        workflow=workflow,

                        thread_id=thread_id,

                        result=result
                    )
                )

            except Exception:

                logging.exception(
                    "QueryPilot workflow execution failed"
                )

                continue

            total_latency = (
                time.perf_counter()
                - start_time
                - clarification_wait
            )

            turn_usage = result.get(
                "token_usage"
            ) or empty_usage_summary()

            conversation_usage = add_usage_summaries(
                conversation_usage,
                turn_usage,
            )

            # --------------------------------------
            # Display intermediate agent outputs
            # --------------------------------------

            if DEBUG:

                display_supervisor(result)

                display_retrieval(result)

                display_live_schema(result)

                display_query_plan(result)

                display_generated_sql(result)

                display_sql_validation(result)

                display_execution_result(result)

            # --------------------------------------
            # Final user response
            # --------------------------------------

            display_final_response(result)

            # Always show tokens / cost for this turn
            display_token_usage(
                turn_usage=turn_usage,
                conversation_usage=conversation_usage,
            )

            # --------------------------------------
            # Errors and latency
            # --------------------------------------

            if DEBUG:

                display_errors(result)

                display_performance(
                    result=result,
                    total_latency=total_latency
                )

    except (KeyboardInterrupt, EOFError):

        print("\n\nQueryPilot stopped.")

    except Exception:

        logging.exception(
            "Application initialization failed"
        )

    finally:

        # Close PostgreSQL connection pool
        if workflow is not None:

            database = getattr(
                workflow,
                "database",
                None
            )

            if database is not None:

                database.close()

                print(
                    "\nDatabase connection pool closed."
                )


# ==================================================
# ENTRY POINT
# ==================================================

if __name__ == "__main__":

    main()
