from langchain.chat_models import init_chat_model

from langgraph.graph import (
    START,
    END,
    StateGraph
)

from langgraph.checkpoint.memory import (
    InMemorySaver
)

from langgraph.types import (
    Command,
    interrupt
)

from src.workflow.state import QueryPilotState

from src.config import (
    LLM_MODEL,
    REASONING_EFFORT,
    MAX_CLARIFICATION_ROUNDS,
    MAX_RETRIEVAL_RETRIES,
    MAX_RESULT_ROWS,
    MAX_SQL_RETRIES,
    LLM_INPUT_COST_PER_1M,
    LLM_OUTPUT_COST_PER_1M,
    LLM_CACHED_INPUT_COST_PER_1M,
)

from src.utils.token_usage import (
    add_usage_summaries,
    summarize_usage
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
        self.max_sql_retries = MAX_SQL_RETRIES
        self.max_clarifications = MAX_CLARIFICATION_ROUNDS
        self._turn_usage = {}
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

            "clarification_question": (
                output.get("understanding") or {}
            ).get("clarification_question"),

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
            ),

            missing_information=state.get(
                "missing_information", []
            )
        )

        updates = {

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

        # Surface planner clarification to the same
        # field used by ask_clarification.
        if (
            plan.requires_clarification
            and plan.clarification_question
        ):

            updates["clarification_question"] = (
                plan.clarification_question
            )

        return updates

    # =======================================
    # NODE 5 — PREPARE CORRECTIVE RETRIEVAL
    # =======================================

    @timed_node
    def prepare_retry(
        self,
        state: QueryPilotState
    ):

        attempted = {

            " ".join(query.lower().split())

            for query in state.get(
                "attempted_queries", []
            )
        }

        # Only re-run queries that have not already
        # been attempted in this turn.
        retrieval_queries = [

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

        return {

            "retrieval_queries": retrieval_queries,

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
        retry_count = state.get(
        "sql_retry_count", 0
    )


        result = self.sql_agent.run(

            user_query=state["user_query"],

            query_plan=state["query_plan"],

            live_schema=state["live_schema"],

            previous_sql=state.get("previous_sql", ""),

            validation_errors=state.get("validation_errors", []),

            retry_count=retry_count
        )

        return {

            "generated_sql": result.sql,

            "sql_explanation": result.explanation,

            "validated_sql": "",

            "sql_is_valid": False,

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

        sql_attempts = list(
            state.get("sql_attempts", [])
        )

        sql_attempts.append({

            "attempt": (
                state.get("sql_retry_count", 0) + 1
            ),

            "sql": state["generated_sql"],

            "is_valid": result["is_valid"],

            "errors": result["errors"],

            "validated_sql": result.get("sql")
        })

        return {

        "validated_sql": result["sql"] or "",

        "sql_is_valid": result["is_valid"],

        "validation_errors": result["errors"],

        "sql_attempts": sql_attempts,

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

        if action == "REJECT_PROHIBITED":

            ambiguities = understanding.get(
                "ambiguities", []
            )

            answer = " ".join(
                str(item) for item in ambiguities
            ) or state.get("routing_reason") or (
                "That operation is not allowed. "
                "I can only answer questions by reading data."
            )

            return {

                "answer": str(answer),

                "status": "prohibited"
            }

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

    
    @timed_node
    def prepare_sql_retry(self, state):

        retry_count = (
            state.get("sql_retry_count", 0) + 1
        )

        print(
            f"\nPreparing SQL correction "
            f"{retry_count}/{self.max_sql_retries}"
        )

        print(
            "Validation errors:",
            state.get("validation_errors", [])
        )

        return {

            "previous_sql": state["generated_sql"],

            "sql_retry_count": retry_count,

            "validated_sql": "",

            "sql_is_valid": False,

            "status": "retrying_sql_generation"
        }


    # =======================================
    # DIRECT CLARIFICATION
    # Do not wrap this node with timed_node.
    # interrupt() raises GraphInterrupt, and that
    # decorator would turn the pause into an error.
    # =======================================

    @staticmethod
    def clarification_question(state):

        understanding = state.get("understanding") or {}

        question = understanding.get(
            "clarification_question"
        )

        if isinstance(question, str) and question.strip():

            return " ".join(question.split())

        query_plan = state.get("query_plan") or {}

        plan_question = query_plan.get(
            "clarification_question"
        )

        if (
            isinstance(plan_question, str)
            and plan_question.strip()
        ):

            return " ".join(plan_question.split())

        date_expression = understanding.get(
            "date_expression"
        )

        if (
            date_expression
            and state.get("resolved_date_range") is None
        ):

            return (
                "Could you clarify the date range "
                f"for '{date_expression}'?"
            )

        ambiguities = [

            " ".join(str(item).split())

            for item in (
                understanding.get("ambiguities") or []
            )

            if str(item).strip()
        ]

        if ambiguities:

            return " ".join(ambiguities)

        reason = state.get("routing_reason")

        if isinstance(reason, str) and reason.strip():

            return " ".join(reason.split())

        stored = state.get("clarification_question")

        if isinstance(stored, str) and stored.strip():

            return " ".join(stored.split())

        return (
            "Could you clarify what information you want?"
        )

    @staticmethod
    def _with_clarification_context(
        state,
        question,
        reply
    ):

        import json

        note = json.dumps(

            {
                "supervisor_clarification": question,
                "user_reply": reply
            },

            ensure_ascii=False
        )

        prior = state.get("conversation_context") or ""

        if prior.strip():

            return prior + "\n" + note

        return note

    def ask_clarification(
        self,
        state: QueryPilotState
    ):

        question = self.clarification_question(state)

        count = state.get("clarification_count", 0)

        if count >= self.max_clarifications:

            return {

                "clarification_question": question,

                "answer": (
                    f"{question}\n\n"
                    "I still need a more specific answer "
                    "before I can run this request."
                ),

                "response_table": None,

                "status": "clarification_unresolved"
            }

        # Pauses the graph until the caller resumes
        # with the user's reply.
        reply = interrupt({

            "clarification_question": question
        })

        reply = " ".join(str(reply or "").split())

        if not reply:

            return {

                "clarification_question": question,

                "answer": (
                    "I need that detail before I can "
                    "answer this request."
                ),

                "response_table": None,

                "status": "clarification_cancelled"
            }

        original = (
            state.get("original_user_query")
            or state.get("user_query")
            or ""
        )

        answers = list(
            state.get("clarification_answers") or []
        )

        answers.append(reply)

        clarified_query = "\n".join(

            [original]

            + [

                f"User clarification {index}: {answer}"

                for index, answer in enumerate(
                    answers,
                    start=1
                )
            ]
        )

        return {

            "user_query": clarified_query,

            "original_user_query": original,

            "clarification_question": question,

            "clarification_answer": reply,

            "clarification_answers": answers,

            "clarification_count": count + 1,

            "conversation_context": (
                self._with_clarification_context(
                    state,
                    question,
                    reply
                )
            ),

            "next_action": "",

            "routing_reason": "",

            "understanding": {},

            "supervisor_output": {},

            "complexity": "",

            "resolved_date_range": None,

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

            "sql_retry_count": 0,

            "previous_sql": "",

            "sql_attempts": [],

            "sql_result": {},

            "response_data": {},

            "response_table": None,

            "answer": "",

            "status": "clarification_received",

            "error": ""
        }

    def route_after_clarification(self, state):

        if state.get("status") == "clarification_received":

            return "run_supervisor"

        return "save_conversation"

    # =======================================
    # ROUTING FUNCTIONS
    # =======================================

    def route_supervisor(self, state):

        if state.get("status") == "error":

            return "handle_failure"

        if state.get("next_action") == "ASK_CLARIFICATION":

            return "ask_clarification"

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
                return "ask_clarification"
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

        query_plan = state.get("query_plan") or {}

        clarification_question = (
            query_plan.get("clarification_question")
            or state.get("clarification_question")
        )

        retries_exhausted = state.get(
            "retrieval_retry_count", 0
        ) >= self.max_retries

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

        # Prefer another retrieval pass when the planner
        # produced fresh additional queries.
        if (
            not retries_exhausted
            and additional_queries
        ):

            return "prepare_retry"

        # After retries (or when no new queries remain),
        # ask the user if the planner raised a clarification.
        if (
            query_plan.get("requires_clarification")
            and clarification_question
        ):

            return "ask_clarification"

        if retries_exhausted or not additional_queries:

            return "handle_failure"

        return "prepare_retry"

    
    def route_sql_validation(self, state):

        # Unexpected internal error

        if state.get("status") == "error":

            return "handle_failure"

        # SQL passed validation

        if state.get("sql_is_valid"):

            return "execute_sql"

        # Maximum retries reached

        retry_count = state.get(
            "sql_retry_count", 0
        )

        if retry_count >= self.max_sql_retries:

            return "handle_failure"

        # No useful validation feedback

        if not state.get("validation_errors"):

            return "handle_failure"

        # Stop if SQL generation repeated the same
        # rejected SQL without making progress

        current_sql = state.get(
            "generated_sql", ""
        ).strip()

        previous_sql = state.get(
            "previous_sql", ""
        ).strip()

        if previous_sql and current_sql == previous_sql:

            return "handle_failure"

        # Prepare another SQL generation attempt

        return "prepare_sql_retry"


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

            "ask_clarification": self.ask_clarification,

            "save_conversation": self.save_conversation,

            "prepare_sql_retry": self.prepare_sql_retry,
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

                "ask_clarification": "ask_clarification",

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
                "ask_clarification": "ask_clarification",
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

                "ask_clarification": "ask_clarification",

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

                "prepare_sql_retry": "prepare_sql_retry",

                "handle_failure": "handle_failure"
            }
        )

        builder.add_conditional_edges(

            "prepare_sql_retry",

            self.route_error,

            {

                "continue": "generate_sql",

                "failure": "handle_failure"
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

        builder.add_conditional_edges(

            "ask_clarification",

            self.route_after_clarification,

            {

                "run_supervisor": "run_supervisor",

                "save_conversation": "save_conversation"
            }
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

        config = self._run_config(thread_id)

        snapshot = self.graph.get_state(
            config
        )

        # A previous turn can still be waiting on the user.
        # Close it before starting a new question on this thread.
        if snapshot.interrupts:

            self.graph.invoke(

                Command(resume=""),

                config=config
            )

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

            "original_user_query": user_query,

            "clarification_question": None,

            "clarification_answer": "",

            "clarification_answers": [],

            "clarification_count": 0,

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

            # SQL self-correction state
            "sql_retry_count": 0,
            "previous_sql": "",
            "sql_attempts": [],

            "sql_result": {},

            "response_data": {},

            "response_table": None,

            "answer": "",

            "timings": {},

            "token_usage": {},

            "status": "started",

            "error": ""
        }

        from langchain_core.callbacks import (
            get_usage_metadata_callback
        )

        with get_usage_metadata_callback() as cb:

            result = self.graph.invoke(

                initial_state,

                config=config
            )

        return self._attach_token_usage(

            result,

            cb.usage_metadata,

            thread_id,

            accumulate=False
        )

    def _run_config(self, thread_id):

        return {

            "configurable": {

                "thread_id": thread_id
            },

            "recursion_limit": (

                25

                + 5 * self.max_retries

                + 4 * self.max_sql_retries

                + 3 * self.max_clarifications
            )
        }

    def _attach_token_usage(

        self,

        result,

        usage_metadata,

        thread_id,

        accumulate
    ):

        summary = summarize_usage(

            usage_metadata,

            default_input_price_per_1m=(
                LLM_INPUT_COST_PER_1M
            ),

            default_output_price_per_1m=(
                LLM_OUTPUT_COST_PER_1M
            ),

            default_cached_input_price_per_1m=(
                LLM_CACHED_INPUT_COST_PER_1M
            ),
        )

        if accumulate:

            summary = add_usage_summaries(

                self._turn_usage.get(thread_id),

                summary
            )

        self._turn_usage[thread_id] = summary

        if isinstance(result, dict):

            result["token_usage"] = summary

        return result

    def pending_clarification(self, thread_id):

        snapshot = self.graph.get_state(

            self._run_config(thread_id)
        )

        for item in snapshot.interrupts:

            value = item.value

            if isinstance(value, dict):

                question = value.get(
                    "clarification_question"
                )

                if question:

                    return str(question)

            elif isinstance(value, str) and value.strip():

                return value.strip()

        return None

    def resume(self, thread_id, reply):

        from langchain_core.callbacks import (
            get_usage_metadata_callback
        )

        config = self._run_config(thread_id)

        with get_usage_metadata_callback() as cb:

            result = self.graph.invoke(

                Command(resume=reply),

                config=config
            )

        return self._attach_token_usage(

            result,

            cb.usage_metadata,

            thread_id,

            accumulate=True
        )
