
from dotenv import load_dotenv

load_dotenv(".env")

import json
import os

from typing import Any, Optional
from typing_extensions import TypedDict

from langchain.chat_models import init_chat_model

from langgraph.graph import (
    START,
    END,
    StateGraph
)

from src.models import (
    QueryUnderstanding,
    QueryComplexity,
    SupervisorResult
)

from src.agent.Supervisor import (
    PROMPT,
    validate_query_output,
    resolve_dates,
    calculate_complexity,
    decide_next_action
)


# ==================================================
# 1. SUPERVISOR STATE
# ==================================================

class SupervisorState(TypedDict, total=False):

    user_query: str

    conversation_context: str

    timezone_name: str

    understanding: dict[str, Any]

    complexity: str

    resolved_date_range: Optional[dict[str, str]]

    next_action: str

    routing_reason: str

    error: str


# ==================================================
# 2. SUPERVISOR AGENT
# ==================================================

class Supervisor:

    def __init__(
        self,
        model_name: str = "gpt-6-luna",
        reasoning_effort: str = "low"
    ):

        # ------------------------------------------
        # Validate environment variables
        # ------------------------------------------

        api_key = os.getenv("OPENAI_API_KEY")

        if not api_key:

            raise ValueError(
                "OPENAI_API_KEY is missing. "
                "Add it to your environment or .env file."
            )

        # ------------------------------------------
        # Initialize LLM
        # ------------------------------------------

        self.llm = init_chat_model(
            model=model_name,
            reasoning_effort=reasoning_effort
        )

        # ------------------------------------------
        # Structured output
        # ------------------------------------------

        self.structured_llm = (
            self.llm.with_structured_output(
                QueryUnderstanding
            )
        )

        # ------------------------------------------
        # Build LLM chain
        # ------------------------------------------

        self.chain = PROMPT | self.structured_llm

        # ------------------------------------------
        # Compile Supervisor LangGraph
        # ------------------------------------------

        self.graph = self._build_graph()


    # ==================================================
    # NODE 1: UNDERSTAND USER QUERY
    # ==================================================

    def understand_query(
        self,
        state: SupervisorState
    ) -> dict[str, Any]:

        """
        The single generative LLM call in Agent 1.

        Extracts entities, metrics, filters, intent,
        grouping, sorting and other constraints.
        """

        user_query = state["user_query"]

        conversation_context = (
            state.get("conversation_context")
            or "No previous context."
        )

        parsed = self.chain.invoke({

            "user_query": user_query,

            "conversation_context": conversation_context
        })

        # Validate structured LLM output
        parsed = validate_query_output(parsed)

        return {

            "understanding": parsed.model_dump(
                mode="json"
            )
        }


    # ==================================================
    # NODE 2: PROCESS QUERY
    # ==================================================

    def process_query(
        self,
        state: SupervisorState
    ) -> dict[str, Any]:

        """
        Deterministic processing.

        No additional LLM call is required.

        Responsibilities:
        - Validate query understanding.
        - Resolve dates.
        - Calculate complexity.
        - Determine the next action.
        """

        # Convert dictionary into Pydantic object
        q = QueryUnderstanding.model_validate(
            state["understanding"]
        )

        # ------------------------------------------
        # Resolve date expressions
        # ------------------------------------------

        date_range = resolve_dates(

            expression=q.date_expression,

            timezone_name=state.get(
                "timezone_name",
                "Asia/Kolkata"
            )
        )

        # ------------------------------------------
        # Calculate query complexity
        # ------------------------------------------

        complexity = calculate_complexity(q)

        # ------------------------------------------
        # Determine routing action
        # ------------------------------------------

        next_action, reason = decide_next_action(q)

        # ------------------------------------------
        # Handle unresolved date expressions
        # ------------------------------------------

        if q.date_expression and date_range is None:

            message = (
                f"Date phrase '{q.date_expression}' "
                "could not be resolved by the "
                "current date resolver."
            )

            q.assumptions.append(message)

            question = (
                f"Could you clarify the date range "
                f"for '{q.date_expression}'?"
            )

            if not q.clarification_question:

                q.clarification_question = question

            # Do not proceed with a database query
            # when a requested date cannot be resolved.
            if next_action == "RETRIEVE_CONTEXT":

                next_action = "ASK_CLARIFICATION"

                reason = question

                if question not in q.ambiguities:

                    q.ambiguities.append(question)

        # ------------------------------------------
        # Return updated state
        # ------------------------------------------

        return {

            "understanding": q.model_dump(
                mode="json"
            ),

            "complexity": complexity.value,

            "resolved_date_range": date_range,

            "next_action": next_action,

            "routing_reason": reason
        }


    # ==================================================
    # BUILD SUPERVISOR LANGGRAPH
    # ==================================================

    def _build_graph(self):

        builder = StateGraph(
            SupervisorState
        )

        # ------------------------------------------
        # Register nodes
        # ------------------------------------------

        builder.add_node(
            "understand_query",
            self.understand_query
        )

        builder.add_node(
            "process_query",
            self.process_query
        )

        # ------------------------------------------
        # Connect nodes
        # ------------------------------------------

        builder.add_edge(
            START,
            "understand_query"
        )

        builder.add_edge(
            "understand_query",
            "process_query"
        )

        builder.add_edge(
            "process_query",
            END
        )

        # Compile graph
        return builder.compile()


    # ==================================================
    # RUN SUPERVISOR AGENT
    # ==================================================

    def run(
        self,
        user_query: str,
        conversation_context: str = "",
        timezone_name: str = "Asia/Kolkata"
    ) -> SupervisorResult:

        user_query = user_query.strip()

        if not user_query:

            raise ValueError(
                "User query cannot be empty."
            )

        # ------------------------------------------
        # Execute Supervisor LangGraph
        # ------------------------------------------

        state = self.graph.invoke({

            "user_query": user_query,

            "conversation_context": conversation_context,

            "timezone_name": timezone_name
        })

        # ------------------------------------------
        # Convert understanding into Pydantic model
        # ------------------------------------------

        understanding = (
            QueryUnderstanding.model_validate(
                state["understanding"]
            )
        )

        # ------------------------------------------
        # Return structured Supervisor output
        # ------------------------------------------

        return SupervisorResult(

            understanding=understanding,

            complexity=QueryComplexity(
                state["complexity"]
            ),

            resolved_date_range=state.get(
                "resolved_date_range"
            ),

            next_action=state["next_action"],

            routing_reason=state["routing_reason"]
        )


# ==================================================
# INDEPENDENT AGENT TESTING
# ==================================================

if __name__ == "__main__":

    agent = Supervisor()

    while True:

        question = input(
            "\nAsk a question: "
        ).strip()

        if question.lower() in ["exit", "quit"]:

            break

        if not question:

            continue

        try:

            result = agent.run(
                user_query=question
            )

            print("\n========== AGENT 1 RESULT ==========")

            print(

                json.dumps(

                    result.model_dump(
                        mode="json"
                    ),

                    indent=2,

                    ensure_ascii=False
                )
            )

        except Exception as error:

            print(f"\nSupervisor error: {error}")
