
import os

from dotenv import load_dotenv

load_dotenv(".env")


# --------------------------------------------------
# OPENAI EMBEDDING CONFIGURATION
# --------------------------------------------------

EMBEDDING_MODEL = os.getenv(
    "EMBEDDING_MODEL",
    "text-embedding-3-small"
)

EMBEDDING_DIMENSION = int(
    os.getenv("EMBEDDING_DIMENSION", "1536")
)


# --------------------------------------------------
# QDRANT CONFIGURATION
# --------------------------------------------------

COLLECTION_NAME = "chinook_db"

DENSE_VECTOR_NAME = "text-dense"

SPARSE_VECTOR_NAME = "text-sparse"

SPARSE_MODEL = "Qdrant/bm25"

BATCH_SIZE = 32


# --------------------------------------------------
# HYBRID RETRIEVAL CONFIGURATION
# --------------------------------------------------

DENSE_TOP_K = 20

SPARSE_TOP_K = 20

HYBRID_TOP_K = 10

HYBRID_ALPHA = 0.5


# --------------------------------------------------
# CROSS-ENCODER RERANKING CONFIGURATION
# --------------------------------------------------

RERANKER_MODEL = "BAAI/bge-reranker-base"

RERANKER_TOP_K = 5

RERANKER_DEVICE = "cpu"

# Multi-query path: per-query CPU rerank is the main latency cost.
# Default off — hybrid-only matched better recall@5 in local ablations.
MULTI_QUERY_USE_RERANKING = os.getenv(
    "MULTI_QUERY_USE_RERANKING",
    "false"
).strip().lower() in {"1", "true", "yes", "on"}




LLM_MODEL = os.getenv("LLM_MODEL", "gpt-6-luna")

REASONING_EFFORT = os.getenv(
    "REASONING_EFFORT",
    "low"
)


# -----------------------------------------
# LLM TOKEN COST (USD per 1M tokens)
# Used when the model is not in the built-in
# price table. Override to match your provider.
# -----------------------------------------

# Defaults match gpt-6-luna standard rates.
LLM_INPUT_COST_PER_1M = float(
    os.getenv("LLM_INPUT_COST_PER_1M", "0.10")
)

LLM_OUTPUT_COST_PER_1M = float(
    os.getenv("LLM_OUTPUT_COST_PER_1M", "0.50")
)

LLM_CACHED_INPUT_COST_PER_1M = float(
    os.getenv("LLM_CACHED_INPUT_COST_PER_1M", "0.01")
)


# -----------------------------------------
# POSTGRESQL CONFIGURATION
# -----------------------------------------

DATABASE_HOST = os.getenv(
    "DATABASE_HOST", "localhost"
)

DATABASE_PORT = int(
    os.getenv("DATABASE_PORT", "5432")
)

DATABASE_NAME = os.getenv(
    "DATABASE_NAME", "chinook"
)

DATABASE_USER = os.getenv(
    "DATABASE_USER"
)

DATABASE_PASSWORD = os.getenv(
    "DATABASE_PASSWORD"
)

DATABASE_DIALECT = os.getenv(
    "DATABASE_DIALECT", "postgresql"
)

DATABASE_SCHEMA = os.getenv(
    "DATABASE_SCHEMA", "public"
)


# -----------------------------------------
# CONNECTION CONFIGURATION
# -----------------------------------------

DATABASE_CONNECT_TIMEOUT = int(
    os.getenv("DATABASE_CONNECT_TIMEOUT", "10")
)

DB_POOL_SIZE = int(
    os.getenv("DB_POOL_SIZE", "5")
)

DB_MAX_OVERFLOW = int(
    os.getenv("DB_MAX_OVERFLOW", "5")
)


# -----------------------------------------
# SQL EXECUTION CONFIGURATION
# -----------------------------------------

MAX_RESULT_ROWS = int(
    os.getenv("MAX_RESULT_ROWS", "100")
)

QUERY_TIMEOUT_SECONDS = int(
    os.getenv("QUERY_TIMEOUT_SECONDS", "10")
)

MAX_RETRIEVAL_RETRIES = int(
    os.getenv("MAX_RETRIEVAL_RETRIES", "2")
)

# SQL self-correction configuration

MAX_SQL_RETRIES = 2

# How many times the supervisor may ask the user
# a direct clarification question in one turn.
MAX_CLARIFICATION_ROUNDS = 2