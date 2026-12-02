from langchain.chat_models import init_chat_model

from langgraph.graph import (
    START,
    END,
    StateGraph
)

from langgraph.checkpoint.memory import (
    InMemorySaver
)

from src.workflow.state import QueryPilotState

from src.config import (
    LLM_MODEL,
    REASONING_EFFORT,
    MAX_RETRIEVAL_RETRIES,
    MAX_RESULT_ROWS
)

# Change this import to the module containing
# your existing Supervisor class
from src.agent.supervisor_agent import Supervisor

from src.agent.knowledge_retrieval import (
    KnowledgeRetrievalAgent
)

from src.utils.logger import timed_node

class QueryPilotWorkflow:

    def __init__(
        self,
        retrieval_actions=None,
        allowed_tables=None,
        retrieval_only=False
    ):

        self.retrieval_actions = set(
            retrieval_actions if retrieval_actions is not None
            else {"RETRIEVE_CONTEXT", "KNOWLEDGE_RETRIEVAL"}
        )

        self.max_retries = MAX_RETRIEVAL_RETRIES
        self.retrieval_only = retrieval_only
        self.allowed_tables = allowed_tables
        self.database = None

        # -----------------------------------
        # Initialize shared LLM
        # -----------------------------------

        self.llm = init_chat_model(

            model=LLM_MODEL,

            reasoning_effort=REASONING_EFFORT
        )

        # -----------------------------------
        # Agent 1 — Existing Supervisor
        # -----------------------------------

        self.supervisor = Supervisor(

            model_name=LLM_MODEL,

            reasoning_effort=REASONING_EFFORT
        )

        # -----------------------------------
        # Agent 2 — Knowledge Retrieval
        # Lazy initialization
        # -----------------------------------

        self.knowledge_agent = None

        # -----------------------------------
        # Conversation memory
        # -----------------------------------

        self.memory = InMemorySaver()

        # Compile complete application graph
        self.graph = self._build_graph()

    def _initialize_downstream(self):
        if self.database is not None:
            return

        from src.agent.schema_verification import (
            SchemaVerificationAgent
        )
        from src.agent.sql_generation import (
            SQLGenerationAgent
        )
        from src.agent.response_generation import (
            ResponseGenerationAgent
        )
        from src.database.connection import (
            DatabaseConnection
        )
        from src.database.schema_inspector import (
            SchemaInspector
        )
        from src.database.sql_validator import (
            SQLValidator
        )
        from src.database.sql_executor import (
            SQLExecutor
        )

        # -----------------------------------
        # Agent 3 — Schema Verification
        # -----------------------------------

        self.schema_agent = (
            SchemaVerificationAgent(
                llm=self.llm
            )
        )

        # -----------------------------------
        # Agent 4 — SQL Generation
        # -----------------------------------

        self.sql_agent = SQLGenerationAgent(

            llm=self.llm,

            max_rows=MAX_RESULT_ROWS
        )

        # -----------------------------------
        # Agent 5 — SQL Validation
        # -----------------------------------

        self.sql_validator = SQLValidator()

        # -----------------------------------
        # Database components
        # -----------------------------------

        database = DatabaseConnection()

        engine = database.get_engine()

        self.schema_inspector = SchemaInspector(

            engine=engine,

            allowed_tables=self.allowed_tables
        )

        self.executor = SQLExecutor(

            engine=engine,

            validator=self.sql_validator
        )

        # -----------------------------------
        # Response generation
        # -----------------------------------

        self.response_agent = (
            ResponseGenerationAgent()
        )
        self.database = database

    # =======================================
    # NODE 1 — SUPERVISOR
    # =======================================

    @timed_node
    def run_supervisor(
        self,
        state: QueryPilotState
    ):

        result = self.supervisor.run(

            user_query=state["user_query"],

            conversation_context=state.get(
                "conversation_context",
                ""
            ),

            timezone_name=state.get(
                "timezone_name",
                "Asia/Kolkata"
            )
        )

        output = result.model_dump(
            mode="json"
        )

        return {

            "supervisor_output": output,

            "understanding": output[
                "understanding"
            ],

            "complexity": output[
                "complexity"
            ],

            "resolved_date_range": output.get(
                "resolved_date_range"
            ),

            "next_action": output[
                "next_action"
            ],

            "routing_reason": output[
                "routing_reason"
            ],

            "status": "supervisor_completed"
        }

    # =======================================
    # NODE 2 — KNOWLEDGE RETRIEVAL
    # =======================================

    @timed_node
    def retrieve_knowledge(
        self,
        state: QueryPilotState
    ):

        if self.knowledge_agent is None:

            self.knowledge_agent = (
                KnowledgeRetrievalAgent()
            )

        queries = state.get(
            "retrieval_queries", []
        )

        # Initial retrieval
        if not queries:

            queries = (
                self.knowledge_agent.build_queries(

                    user_query=state["user_query"],

                    understanding=state[
                        "understanding"
                    ]
                )
            )

        result = self.knowledge_agent.retrieve(

            queries=queries,

            previous_documents=state.get(
                "retrieved_documents", []
            ),

            attempted_queries=state.get(
                "attempted_queries", []
            )
        )

        return {

            "retrieval_queries": queries,

            "retrieved_documents": result[
                "documents"
            ],

            "attempted_queries": result[
                "attempted_queries"
            ],

            "status": "retrieval_completed"
        }

    # =======================================
    # NODE 3 — READ LIVE DATABASE SCHEMA
    # =======================================

    @timed_node
    def inspect_database(
        self,
        state: QueryPilotState
    ):

        self._initialize_downstream()
        schema = self.schema_inspector.get_schema()

        return {

            "live_schema": schema,

            "status": "schema_loaded"
        }

    # =======================================
    # NODE 4 — SCHEMA VERIFICATION
    # =======================================

    @timed_node
    def verify_schema(
        self,
        state: QueryPilotState
    ):

        plan = self.schema_agent.run(

            user_query=state["user_query"],

            understanding=state[
                "understanding"
            ],

            date_range=state.get(
                "resolved_date_range"
            ),

            documents=state.get(
                "retrieved_documents", []
            ),

            live_schema=state[
                "live_schema"
            ],

            attempted_queries=state.get(
                "attempted_queries", []
            )
        )

        return {

            "query_plan": plan.model_dump(
                mode="json"
            ),

            "is_sufficient": plan.is_sufficient,

            "missing_information": (
                plan.missing_information
            ),

            "additional_queries": (
                plan.additional_queries
            ),

            "status": "planning_completed"
        }

    # =======================================
    # NODE 5 — PREPARE CORRECTIVE RETRIEVAL
    # =======================================

    @timed_node
    def prepare_retry(
        self,
        state: QueryPilotState
    ):

        return {

            "retrieval_queries": state[
                "additional_queries"
            ],

            "retrieval_retry_count": (

                state.get(
                    "retrieval_retry_count",
                    0
                )

                + 1
            ),

            "status": "retrying_retrieval"
        }

    # =======================================
    # NODE 6 — SQL GENERATION
    # =======================================

    @timed_node
    def generate_sql(
        self,
        state: QueryPilotState
    ):

        result = self.sql_agent.run(

            user_query=state["user_query"],

            query_plan=state["query_plan"],

            live_schema=state["live_schema"]
        )

        return {

            "generated_sql": result.sql,

            "sql_explanation": result.explanation,

            "status": "sql_generated"
        }

    # =======================================
    # NODE 7 — SQL VALIDATION
    # =======================================

    @timed_node
    def validate_sql(
        self,
        state: QueryPilotState
    ):

        result = self.sql_validator.validate(

            sql=state["generated_sql"],

            query_plan=state["query_plan"],

            live_schema=state["live_schema"]
        )

        return {

            "validated_sql": result["sql"] or "",

            "sql_is_valid": result["is_valid"],

            "validation_errors": result["errors"],

            "status": (

                "sql_validated"

                if result["is_valid"]

                else "sql_rejected"
            )
        }

    # =======================================
    # NODE 8 — SQL EXECUTION
    # =======================================

    @timed_node
    def execute_sql(
        self,
        state: QueryPilotState
    ):

        result = self.executor.execute(

            sql=state["validated_sql"],

            query_plan=state["query_plan"],

            live_schema=state["live_schema"]
        )

        return {

            "sql_result": result,

            "status": result["status"]
        }

    # =======================================
    # NODE 9 — RESPONSE GENERATION
    # =======================================

    @timed_node
    def generate_response(
        self,
        state: QueryPilotState
    ):

        response = self.response_agent.run(

            user_query=state["user_query"],

            sql_result=state["sql_result"]
        )

        return {

            "answer": response["answer"],

            "response_table": response["table"],

            "response_data": response,

            "status": (

                "completed"

                if state["sql_result"]["status"] == "success"

                else "execution_error"
            )
        }

    # =======================================
    # NODE 10 — HANDLE FAILURE
    # =======================================

    def handle_failure(
        self,
        state: QueryPilotState
    ):

        status = state.get("status")

        if status == "error":

            answer = (
                "The request could not be completed "
                "because a processing step failed."
            )

        elif status == "sql_rejected":

            answer = (
                "The generated query failed "
                "SQL safety or schema validation."
            )

        else:

            answer = (
                "I could not verify enough database "
                "information to safely generate SQL."
            )

        return {

            "answer": answer,

            "response_table": None,

            "status": (
                status
                if status in {"error", "sql_rejected"}
                else "insufficient_context"
            )
        }

    # =======================================
    # NODE 11 — NON-DATABASE RESPONSE
    # =======================================

    def handle_other_action(
        self,
        state: QueryPilotState
    ):

        understanding = state.get(
            "understanding", {}
        )

        action = state.get("next_action")
        answer = understanding.get("clarification_question")
        if action == "RETRIEVE_CONTEXT" and understanding.get("date_expression") and state.get("resolved_date_range") is None:
            return {"answer": "Please specify the requested date range more precisely.",
                    "next_action": "ASK_CLARIFICATION", "status": "supervisor_routed"}
        if not answer and action == "ASK_CLARIFICATION":
            answer = " ".join(str(item) for item in understanding.get("ambiguities", []))

        if not answer:

            answer = state.get(
                "routing_reason"
            )

        if not answer:

            answer = (
                "Please clarify your database request."
            )

        return {

            "answer": str(answer),

            "status": "supervisor_routed"
        }

    # =======================================
    # NODE 12 — UPDATE CONVERSATION MEMORY
    # =======================================

    def save_conversation(
        self,
        state: QueryPilotState
    ):

        history = list(
            state.get("history", [])
        )

        history.append({

            "user_query": state["user_query"],

            "answer": state.get("answer", ""),

            "understanding": state.get(
                "understanding", {}
            ),

            "resolved_date_range": state.get(
                "resolved_date_range"
            ),

            "status": state.get("status")
        })

        # Retain last 5 turns in the active context
        history = history[-5:]

        return {
            "history": history
        }

    # =======================================
    # ROUTING FUNCTIONS
    # =======================================

    def route_supervisor(self, state):

        if state.get("status") == "error":

            return "handle_failure"

        if state.get("next_action") in self.retrieval_actions:

            return "retrieve_knowledge"

        return "handle_other_action"

    def route_after_retrieval(self, state):
        if state.get("status") == "error":
            return "handle_failure"
        if state.get("next_action") == "KNOWLEDGE_RETRIEVAL":
            return "finish_retrieval"
        if self.retrieval_only:
            return "finish_retrieval"
        if state.get("next_action") == "RETRIEVE_CONTEXT":
            if (state.get("understanding", {}).get("date_expression")
                    and state.get("resolved_date_range") is None):
                return "handle_other_action"
            return "inspect_database"
        return "handle_failure"

    def finish_retrieval(self, state):
        documents = state.get("retrieved_documents", [])
        return {
            "status": "retrieval_completed" if documents else "no_documents",
            "answer": f"Retrieved {len(documents)} unique documentation nodes." if documents
                      else "No documentation was retrieved.",
            "response_table": None,
        }

    def route_schema(self, state):

        if state.get("status") == "error":

            return "handle_failure"

        if state.get("is_sufficient"):

            return "generate_sql"

        if state.get(
            "retrieval_retry_count", 0
        ) >= self.max_retries:

            return "handle_failure"

        attempted = {

            " ".join(query.lower().split())

            for query in state.get(
                "attempted_queries", []
            )
        }

        additional_queries = [

            query

            for query in state.get(
                "additional_queries", []
            )

            if (
                query.strip()

                and " ".join(
                    query.lower().split()
                ) not in attempted
            )
        ]

        if not additional_queries:

            return "handle_failure"

        return "prepare_retry"

    def route_sql_validation(self, state):

        if (
            state.get("status") != "error"

            and state.get("sql_is_valid")
        ):

            return "execute_sql"

        return "handle_failure"

    @staticmethod
    def route_error(state):

        if state.get("status") == "error":

            return "failure"

        return "continue"

    # =======================================
    # BUILD THE GRAPH
    # =======================================

    def _build_graph(self):

        builder = StateGraph(
            QueryPilotState
        )

        nodes = {

            "run_supervisor": self.run_supervisor,

            "retrieve_knowledge": self.retrieve_knowledge,
            "finish_retrieval": self.finish_retrieval,

            "inspect_database": self.inspect_database,

            "verify_schema": self.verify_schema,

            "prepare_retry": self.prepare_retry,

            "generate_sql": self.generate_sql,

            "validate_sql": self.validate_sql,

            "execute_sql": self.execute_sql,

            "generate_response": self.generate_response,

            "handle_failure": self.handle_failure,

            "handle_other_action": self.handle_other_action,

            "save_conversation": self.save_conversation
        }

        for name, function in nodes.items():

            builder.add_node(
                name,
                function
            )

        builder.add_edge(
            START,
            "run_supervisor"
        )

        builder.add_conditional_edges(

            "run_supervisor",

            self.route_supervisor,

            {

                "retrieve_knowledge": "retrieve_knowledge",

                "handle_other_action": "handle_other_action",

                "handle_failure": "handle_failure"
            }
        )

        builder.add_conditional_edges(
            "retrieve_knowledge",
            self.route_after_retrieval,
            {
                "inspect_database": "inspect_database",
                "finish_retrieval": "finish_retrieval",
                "handle_other_action": "handle_other_action",
                "handle_failure": "handle_failure"
            }
        )

        builder.add_edge("finish_retrieval", "save_conversation")

        builder.add_conditional_edges(

            "inspect_database",

            self.route_error,

            {

                "continue": "verify_schema",

                "failure": "handle_failure"
            }
        )

        builder.add_conditional_edges(

            "verify_schema",

            self.route_schema,

            {

                "generate_sql": "generate_sql",

                "prepare_retry": "prepare_retry",

                "handle_failure": "handle_failure"
            }
        )

        builder.add_conditional_edges(

            "prepare_retry",

            self.route_error,

            {

                "continue": "retrieve_knowledge",

                "failure": "handle_failure"
            }
        )

        builder.add_conditional_edges(

            "generate_sql",

            self.route_error,

            {

                "continue": "validate_sql",

                "failure": "handle_failure"
            }
        )

        builder.add_conditional_edges(

            "validate_sql",

            self.route_sql_validation,

            {

                "execute_sql": "execute_sql",

                "handle_failure": "handle_failure"
            }
        )

        builder.add_conditional_edges(

            "execute_sql",

            self.route_error,

            {

                "continue": "generate_response",

                "failure": "handle_failure"
            }
        )

        builder.add_conditional_edges(

            "generate_response",

            self.route_error,

            {

                "continue": "save_conversation",

                "failure": "handle_failure"
            }
        )

        builder.add_edge(

            "handle_failure",

            "save_conversation"
        )

        builder.add_edge(

            "handle_other_action",

            "save_conversation"
        )

        builder.add_edge(

            "save_conversation",

            END
        )

        return builder.compile(
            checkpointer=self.memory
        )

    # =======================================
    # RUN APPLICATION
    # =======================================

    def run(
        self,
        user_query,
        thread_id="default",
        timezone_name="Asia/Kolkata"
    ):

        import json

        config = {

            "configurable": {

                "thread_id": thread_id
            },

            "recursion_limit": (
                25 + 5 * self.max_retries
            )
        }

        snapshot = self.graph.get_state(
            config
        )

        history = snapshot.values.get(
            "history", []
        )

        conversation_context = json.dumps(
            history[-5:],
            ensure_ascii=False,
            default=str
        )

        # Reset per-query fields so old SQL, schema,
        # errors and documents cannot leak into a new turn
        initial_state = {

            "user_query": user_query,

            "timezone_name": timezone_name,

            "conversation_context": conversation_context,

            "history": history,

            "supervisor_output": {},

            "understanding": {},

            "complexity": "",

            "resolved_date_range": None,

            "next_action": "",

            "routing_reason": "",

            "retrieval_queries": [],

            "attempted_queries": [],

            "retrieved_documents": [],

            "retrieval_retry_count": 0,

            "live_schema": {},

            "query_plan": {},

            "is_sufficient": False,

            "missing_information": [],

            "additional_queries": [],

            "generated_sql": "",

            "sql_explanation": "",

            "validated_sql": "",

            "sql_is_valid": False,

            "validation_errors": [],

            "sql_result": {},

            "response_data": {},

            "response_table": None,

            "answer": "",

            "timings": {},

            "status": "started",

            "error": ""
        }

        return self.graph.invoke(

            initial_state,

            config=config
        )
