
from typing import Any,Optional

from typing_extensions import TypedDict


class QueryPilotState(TypedDict, total=False):

    # ---------------------------------------
    # Input
    # ---------------------------------------

    user_query: str

    conversation_context: str

    timezone_name: str

    # ---------------------------------------
    # Conversation memory
    # ---------------------------------------

    history: list[dict[str, Any]]

    # ---------------------------------------
    # Agent 1 — Supervisor
    # ---------------------------------------

    supervisor_output: dict[str, Any]

    understanding: dict[str, Any]

    complexity: str

    resolved_date_range: dict | None

    next_action: str

    routing_reason: str

    # ---------------------------------------
    # Agent 2 — Knowledge Retrieval
    # ---------------------------------------

    retrieval_queries: list[str]

    attempted_queries: list[str]

    retrieved_documents: list[dict[str, Any]]

    retrieval_retry_count: int

    # ---------------------------------------
    # Agent 3 — Schema Verification
    # ---------------------------------------

    live_schema: dict[str, Any]

    query_plan: dict[str, Any]

    is_sufficient: bool

    missing_information: list[str]

    additional_queries: list[str]

    # ---------------------------------------
    # Agent 4 — SQL Generation
    # ---------------------------------------

    generated_sql: str

    sql_explanation: str


    # Clarification state
    original_user_query: str

    clarification_question: Optional[str]

    clarification_answer: str

    clarification_answers: list[str]

    clarification_count: int

    # SQL self-correction state
    sql_retry_count: int
    previous_sql: str
    sql_attempts: list[dict[str, Any]]

    # ---------------------------------------
    # Agent 5 — SQL Validation
    # ---------------------------------------

    validated_sql: str

    sql_is_valid: bool

    validation_errors: list[str]

    # ---------------------------------------
    # Execution
    # ---------------------------------------

    sql_result: dict[str, Any]

    # ---------------------------------------
    # Response
    # ---------------------------------------

    answer: str

    response_table: str | None

    response_data: dict[str, Any]

    # ---------------------------------------
    # Monitoring
    # ---------------------------------------

    timings: dict[str, float]

    # Per-turn LLM token usage and estimated cost
    token_usage: dict[str, Any]

    status: str

    error: str
