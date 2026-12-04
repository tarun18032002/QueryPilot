
from typing import Any

from src.config import MULTI_QUERY_USE_RERANKING
from src.query_builder import QueryBuilder
from src.retriever import RetrievalPipeline


class KnowledgeRetrievalAgent:

    def __init__(self):

        self.query_builder = QueryBuilder()

        self.retriever = RetrievalPipeline()

    @staticmethod
    def normalize_query(query):

        return " ".join(
            query.lower().strip().split()
        )

    def build_queries(
        self,
        user_query: str,
        understanding: dict
    ):

        return self.query_builder.build_queries(
            supervisor_output=understanding,
            original_query=user_query
        )

    def retrieve(
        self,
        queries: list[str],
        previous_documents=None,
        attempted_queries=None
    ) -> dict[str, Any]:

        previous_documents = (
            previous_documents or []
        )

        attempted_queries = list(
            attempted_queries or []
        )

        attempted_keys = {
            self.normalize_query(query)
            for query in attempted_queries
        }

        new_queries = []

        for query in queries:

            normalized = self.normalize_query(query)

            if normalized and normalized not in attempted_keys:

                new_queries.append(query)

                attempted_keys.add(normalized)

                attempted_queries.append(query)

        # Preserve documents from earlier retrieval rounds
        documents = {
            doc["node_id"]: {
                **doc,
                "matches": list(doc.get("matches", []))
            }
            for doc in previous_documents
        }

        if new_queries:

            new_documents = (
                self.retriever.retrieve_multiple(
                    queries=new_queries,
                    use_reranking=MULTI_QUERY_USE_RERANKING
                )
            )

            for document in new_documents:

                node_id = document["node_id"]

                if node_id not in documents:

                    documents[node_id] = document

                else:

                    documents[node_id]["matches"].extend(
                        document.get("matches", [])
                    )

        return {

            "documents": list(documents.values()),

            "attempted_queries": attempted_queries,

            "new_queries": new_queries
        }

    def run(
        self,
        user_query: str,
        understanding: dict
    ):

        queries = self.build_queries(
            user_query=user_query,
            understanding=understanding
        )

        return self.retrieve(queries)
