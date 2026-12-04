
from pydantic import BaseModel,Field
from typing import Optional,Any
from enum import Enum

# ---------- 1. Structured output models ----------

class QueryIntent(str, Enum):
    DATABASE_QUERY = "DATABASE_QUERY"
    KNOWLEDGE_QUERY = "KNOWLEDGE_QUERY"
    GENERAL_CONVERSATION = "GENERAL_CONVERSATION"
    CONVERSATION_QUERY = "CONVERSATION_QUERY"
    CLARIFICATION_REQUIRED = "CLARIFICATION_REQUIRED"
    PROHIBITED_OPERATION = "PROHIBITED_OPERATION"


class QueryComplexity(str, Enum):
    LOW = "LOW"
    MEDIUM = "MEDIUM"
    HIGH = "HIGH"


class Metric(BaseModel):
    name: str = Field(description="Business metric requested, e.g. revenue, customer count, average track price.")
    aggregation: Optional[str] = Field(
        default=None,
        description="Requested or implied aggregation, e.g. SUM, COUNT, AVG, MIN, MAX. Null if not clear."
    )


class QueryFilter(BaseModel):
    concept: str = Field(description="Meaning of the filter, not an assumed SQL column name.")
    operator: Optional[str] = Field(default=None, description="Logical operator such as =, >, <, BETWEEN, IN.")
    value: Optional[str] = Field(default=None, description="User-provided filter value.")
    conjunction: Optional[str] = Field(default=None, description="AND or OR when relevant.")


class SortInstruction(BaseModel):
    concept: str = Field(description="What should be sorted, e.g. revenue or customer name.")
    direction: str = Field(description="ASC or DESC.")


class QueryUnderstanding(BaseModel):
    intent: QueryIntent
    requires_database: bool
    entities: list[str] = Field(default_factory=list, description="Logical business entities, e.g. Artist, Album, Customer. Do not invent physical table names.")
    metrics: list[Metric] = Field(default_factory=list)
    filters: list[QueryFilter] = Field(default_factory=list)
    group_by: list[str] = Field(default_factory=list)
    sort: list[SortInstruction] = Field(default_factory=list)
    limit: Optional[int] = Field(default=None, ge=1)
    date_expression: Optional[str] = Field(default=None, description="Original date phrase, e.g. 'in 2023', 'last month', 'last 30 days'. Do not calculate dates.")
    ambiguities: list[str] = Field(default_factory=list, description="Only questions that genuinely require user clarification.")
    assumptions: list[str] = Field(default_factory=list, description="Explicit interpretations made from the user's wording or conversation.")
    confidence: float = Field(ge=0, le=1, description="Confidence in understanding the request, not SQL correctness.")
    clarification_question: Optional[str] = Field(
    default=None,
    description=(
        "A clear, user-facing question to resolve "
        "material ambiguity in the user's request."
    )
)

class SupervisorResult(BaseModel):
    understanding: QueryUnderstanding
    complexity: QueryComplexity
    resolved_date_range: Optional[dict[str, str]] = None
    next_action: str
    routing_reason: str



class ColumnReference(BaseModel):

    table: str

    column: str


class JoinPlan(BaseModel):

    left_table: str

    left_columns: list[str]

    right_table: str

    right_columns: list[str]

    join_type: str = "INNER"


class FilterPlan(BaseModel):

    column: ColumnReference

    operator: str

    value: str


class MetricPlan(BaseModel):

    name: str

    formula: str

    source_columns: list[ColumnReference]

    evidence_node_ids: list[str] = Field(
        default_factory=list
    )


class QueryPlan(BaseModel):

    is_sufficient: bool

    reason: str

    tables: list[str] = Field(
        default_factory=list
    )

    selected_columns: list[ColumnReference] = Field(
        default_factory=list
    )

    joins: list[JoinPlan] = Field(
        default_factory=list
    )

    metrics: list[MetricPlan] = Field(
        default_factory=list
    )

    filters: list[FilterPlan] = Field(
        default_factory=list
    )

    group_by: list[ColumnReference] = Field(
        default_factory=list
    )

    order_by: list[str] = Field(
        default_factory=list
    )

    limit: int | None = None

    missing_information: list[str] = Field(
        default_factory=list
    )

    additional_queries: list[str] = Field(
        default_factory=list
    )

    requires_clarification: bool = Field(
        default=False,
        description=(
            "Whether additional information is "
            "required from the user."
        )
    )

    clarification_question: Optional[str] = Field(
        default=None,
        description=(
            "A specific question to resolve "
            "remaining business ambiguity."
        )
    )

class SQLGenerationResult(BaseModel):

    sql: str

    dialect: str

    explanation: str
