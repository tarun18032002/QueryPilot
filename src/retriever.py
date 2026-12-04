
import os
import time
import threading

from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import List

from dotenv import load_dotenv

from llama_index.core import (
    Settings,
    VectorStoreIndex
)

from llama_index.core.schema import (
    NodeWithScore,
    QueryBundle,
    MetadataMode
)

from llama_index.core.postprocessor import (
    SentenceTransformerRerank
)

from llama_index.embeddings.openai import OpenAIEmbedding

from llama_index.vector_stores.qdrant import QdrantVectorStore

from qdrant_client import QdrantClient, models

load_dotenv(".env")

from src.config import (
    EMBEDDING_MODEL,
    EMBEDDING_DIMENSION,
    COLLECTION_NAME,
    DENSE_VECTOR_NAME,
    SPARSE_VECTOR_NAME,
    SPARSE_MODEL,
    DENSE_TOP_K,
    SPARSE_TOP_K,
    HYBRID_TOP_K,
    HYBRID_ALPHA,
    RERANKER_MODEL,
    RERANKER_TOP_K,
    RERANKER_DEVICE,
    MULTI_QUERY_USE_RERANKING
)


class RetrievalPipeline:

    def __init__(self):

        # --------------------------------------------------
        # CONFIGURATION
        # --------------------------------------------------

        self.collection_name = COLLECTION_NAME

        self.dense_vector_name = DENSE_VECTOR_NAME

        self.sparse_vector_name = SPARSE_VECTOR_NAME

        # Initialize dense embedding model
        self.embed_model = self._initialize_embedding_model()

        # Initialize Qdrant
        self.client = self._initialize_qdrant()

        # Validate collection
        self._validate_collection()

        # Connect to existing vector store
        self.vector_store = self._initialize_vector_store()

        # Load existing vector index
        self.index = self._initialize_index()

        # Initialize hybrid retriever
        self.retriever = self._initialize_retriever()

        # Initialize cross-encoder reranker
        self.reranker = self._initialize_reranker()

        # SentenceTransformer reranking is not thread-safe;
        # hybrid search can still run concurrently.
        self._rerank_lock = threading.Lock()


    # --------------------------------------------------
    # STEP 1: INITIALIZE OPENAI EMBEDDING MODEL
    # --------------------------------------------------

    def _initialize_embedding_model(self):

        api_key = os.getenv("OPENAI_API_KEY")

        if not api_key:

            raise ValueError(
                "OPENAI_API_KEY is missing"
            )

        embed_model = OpenAIEmbedding(

            model=EMBEDDING_MODEL,

            dimensions=EMBEDDING_DIMENSION,

            api_key=api_key
        )

        Settings.embed_model = embed_model

        print("\nEmbedding model initialized")

        return embed_model


    # --------------------------------------------------
    # STEP 2: INITIALIZE QDRANT
    # --------------------------------------------------

    def _initialize_qdrant(self):

        url = os.getenv("DB_URL")

        api_key = os.getenv("DB_API_KEY")

        if not url or not api_key:

            raise ValueError(
                "Qdrant URL or API key is missing"
            )

        client = QdrantClient(

            url=url,

            api_key=api_key,

            timeout=120
        )

        print("\nQdrant connection initialized")

        return client


    # --------------------------------------------------
    # STEP 3: VALIDATE EXISTING COLLECTION
    # --------------------------------------------------

    def _validate_collection(self):

        if not self.client.collection_exists(
            collection_name=self.collection_name
        ):

            raise ValueError(
                f"Collection '{self.collection_name}' "
                "does not exist. Run ingestion first."
            )

        collection_info = self.client.get_collection(
            collection_name=self.collection_name
        )

        params = collection_info.config.params

        dense_vectors = params.vectors

        sparse_vectors = params.sparse_vectors or {}

        # Validate dense vector
        if (
            not isinstance(dense_vectors, dict)

            or self.dense_vector_name not in dense_vectors
        ):

            raise ValueError(
                "Required dense vector is missing"
            )

        # Validate embedding dimensions
        if (
            dense_vectors[self.dense_vector_name].size
            != EMBEDDING_DIMENSION
        ):

            raise ValueError(
                "Embedding dimension mismatch"
            )

        # Validate sparse vector
        if self.sparse_vector_name not in sparse_vectors:

            raise ValueError(
                "Required sparse vector is missing"
            )

        if (
            sparse_vectors[self.sparse_vector_name].modifier
            != models.Modifier.IDF
        ):

            raise ValueError(
                "BM25 IDF modifier is missing. "
                "Run ingestion with --recreate."
            )

        count = self.client.count(
            collection_name=self.collection_name
        ).count

        if count == 0:

            raise ValueError(
                "Collection is empty. Run ingestion first."
            )

        print(
            f"\nCollection validated: "
            f"{self.collection_name}"
        )

        print(f"Stored points: {count}")


    # --------------------------------------------------
    # STEP 4: INITIALIZE QDRANT VECTOR STORE
    # --------------------------------------------------

    def _initialize_vector_store(self):

        vector_store = QdrantVectorStore(

            client=self.client,

            collection_name=self.collection_name,

            enable_hybrid=True,

            fastembed_sparse_model=SPARSE_MODEL,

            dense_vector_name=self.dense_vector_name,

            sparse_vector_name=self.sparse_vector_name
        )

        print(
            "\nHybrid vector store initialized"
        )

        return vector_store


    # --------------------------------------------------
    # STEP 5: LOAD EXISTING VECTOR INDEX
    # --------------------------------------------------

    def _initialize_index(self):

        index = VectorStoreIndex.from_vector_store(

            vector_store=self.vector_store,

            embed_model=self.embed_model
        )

        print(
            "\nExisting Qdrant index loaded"
        )

        return index


    # --------------------------------------------------
    # STEP 6: INITIALIZE HYBRID RETRIEVER
    # --------------------------------------------------

    def _initialize_retriever(self):

        retriever = self.index.as_retriever(

            # Enable hybrid search
            vector_store_query_mode="hybrid",

            # Number of dense candidates
            similarity_top_k=DENSE_TOP_K,

            # Number of sparse candidates
            sparse_top_k=SPARSE_TOP_K,

            # Number of fused candidates
            hybrid_top_k=HYBRID_TOP_K,

            # Fusion weight
            alpha=HYBRID_ALPHA
        )

        print(
            "\nHybrid retriever initialized"
        )

        print(f"Dense Top K: {DENSE_TOP_K}")

        print(f"Sparse Top K: {SPARSE_TOP_K}")

        print(f"Hybrid Top K: {HYBRID_TOP_K}")

        return retriever


    # --------------------------------------------------
    # STEP 7: INITIALIZE CROSS-ENCODER RERANKER
    # --------------------------------------------------

    def _initialize_reranker(self):

        reranker = SentenceTransformerRerank(

            model=RERANKER_MODEL,

            top_n=RERANKER_TOP_K,

            device=RERANKER_DEVICE,

            # Preserve original hybrid retrieval score
            keep_retrieval_score=True,

            trust_remote_code=False
        )

        print(
            "\nCross-encoder reranker initialized"
        )

        print(f"Reranker model: {RERANKER_MODEL}")

        print(f"Reranker Top K: {RERANKER_TOP_K}")

        print(f"Device: {RERANKER_DEVICE}")

        return reranker


    # --------------------------------------------------
    # STEP 8: HYBRID RETRIEVAL
    # --------------------------------------------------

    def hybrid_search(
        self,
        query: str
    ) -> List[NodeWithScore]:

        query = query.strip()

        if not query:

            raise ValueError(
                "Query cannot be empty"
            )

        start_time = time.perf_counter()

        # LlamaIndex performs dense + sparse search
        # followed by hybrid score fusion
        nodes = self.retriever.retrieve(query)

        elapsed = time.perf_counter() - start_time

        print(
            f"\nHybrid search retrieved "
            f"{len(nodes)} nodes"
        )

        print(
            f"Hybrid search latency: "
            f"{elapsed:.3f} seconds"
        )

        return nodes


    # --------------------------------------------------
    # STEP 9: CROSS-ENCODER RERANKING
    # --------------------------------------------------

    def rerank(
        self,
        query: str,
        nodes: List[NodeWithScore]
    ) -> List[NodeWithScore]:

        if not nodes:

            return []

        start_time = time.perf_counter()

        query_bundle = QueryBundle(
            query_str=query
        )

        # Cross-encoder evaluates each query-node pair.
        # Serialize model inference across parallel queries.
        with self._rerank_lock:

            reranked_nodes = self.reranker.postprocess_nodes(

                nodes=nodes,

                query_bundle=query_bundle
            )

        elapsed = time.perf_counter() - start_time

        print(
            f"\nCross-encoder returned "
            f"{len(reranked_nodes)} nodes"
        )

        print(
            f"Reranking latency: "
            f"{elapsed:.3f} seconds"
        )

        return reranked_nodes


    # --------------------------------------------------
    # STEP 10: COMPLETE RETRIEVAL PIPELINE
    # --------------------------------------------------

    def retrieve(
        self,
        query: str,
        use_reranking: bool = True,
        verbose: bool = False
    ) -> List[NodeWithScore]:

        start_time = time.perf_counter()

        # Hybrid search
        nodes = self.hybrid_search(query)

        # Display initial results
        if verbose:

            self._display_results(
                nodes,
                title="BEFORE RERANKING"
            )

        # Cross-encoder reranking
        if use_reranking:

            nodes = self.rerank(
                query=query,
                nodes=nodes
            )

        elapsed = time.perf_counter() - start_time

        print(
            f"\nTotal retrieval pipeline latency: "
            f"{elapsed:.3f} seconds"
        )

        return nodes


    # --------------------------------------------------
    # STEP 11: FORMAT CONTEXT FOR SQL GENERATION
    # --------------------------------------------------

    def get_context(
        self,
        query: str,
        use_reranking: bool = True
    ) -> str:

        nodes = self.retrieve(

            query=query,

            use_reranking=use_reranking
        )

        context_blocks = []

        for index, result in enumerate(nodes, start=1):

            metadata = result.node.metadata

            table_name = metadata.get(
                "table_name",
                "Unknown"
            )

            content = result.node.get_content(
                metadata_mode=MetadataMode.NONE
            )

            context_block = (
                f"Schema {index}\n"
                f"Table: {table_name}\n"
                f"{content}"
            )

            context_blocks.append(context_block)

        return "\n\n".join(context_blocks)


    # --------------------------------------------------
    # STEP 12: DISPLAY RETRIEVAL RESULTS
    # --------------------------------------------------

    def _display_results(
        self,
        nodes: List[NodeWithScore],
        title: str = "RETRIEVAL RESULTS"
    ):

        print(f"\n========== {title} ==========")

        if not nodes:

            print("No relevant nodes found")

            return

        for index, result in enumerate(nodes, start=1):

            metadata = result.node.metadata

            table_name = metadata.get(
                "table_name",
                "Unknown"
            )

            retrieval_score = metadata.get(
                "retrieval_score"
            )

            print(f"\nResult: {index}")

            print(f"Table: {table_name}")

            if retrieval_score is not None:

                print(
                    f"Original hybrid score: "
                    f"{retrieval_score:.4f}"
                )

                if result.score is not None:

                    print(
                        f"Cross-encoder score: "
                        f"{result.score:.4f}"
                    )

            elif result.score is not None:

                print(
                    f"Hybrid score: "
                    f"{result.score:.4f}"
                )

            print(
                f"Source: "
                f"{metadata.get('file_name', 'Unknown')}"
            )

            print("\nContent:")

            print(
                result.node.get_content(
                    metadata_mode=MetadataMode.NONE
                )
            )

            print("-" * 70)


    
    
    def retrieve_multiple(
        self,
        queries,
        use_reranking=None,
        max_workers=8
    ):

        if use_reranking is None:

            use_reranking = MULTI_QUERY_USE_RERANKING

        unique_nodes = {}
        unique_documents = {}

        # Remove empty and duplicate queries
        queries = list(dict.fromkeys(
            query.strip()
            for query in queries
            if query and query.strip()
        ))

        if not queries:

            return []

        def retrieve_one(query):

            print(f"\nRetrieving query: {query}")

            # Hybrid only here. Per-query CPU rerank was the
            # main latency bottleneck under the parallel lock.
            results = self.retrieve(
                query=query,
                use_reranking=False
            )

            return query, results

        worker_count = max(1, min(len(queries), max_workers))

        print(
            f"\nRetrieving {len(queries)} queries "
            f"in parallel (workers={worker_count}, "
            f"per-query rerank=off)"
        )

        start_time = time.perf_counter()

        # Keep results aligned with input query order
        # so merge/dedupe stays deterministic.
        query_results = [None] * len(queries)

        with ThreadPoolExecutor(
            max_workers=worker_count
        ) as executor:

            future_to_index = {
                executor.submit(
                    retrieve_one,
                    query
                ): index
                for index, query in enumerate(queries)
            }

            for future in as_completed(future_to_index):

                index = future_to_index[future]

                query_results[index] = future.result()

        for query, results in query_results:

            for rank, result in enumerate(
                results,
                start=1
            ):

                node_id = result.node.node_id

                metadata = result.node.metadata

                hybrid_score = (
                    float(result.score)
                    if result.score is not None
                    else None
                )

                if node_id not in unique_documents:

                    unique_nodes[node_id] = result

                    unique_documents[node_id] = {

                        "node_id": str(node_id),

                        "content": result.node.get_content(
                            metadata_mode=MetadataMode.NONE
                        ),

                        "metadata": {
                            key: value
                            for key, value in metadata.items()
                            if key != "retrieval_score"
                        },

                        "matches": []
                    }

                elif (
                    hybrid_score is not None
                    and (
                        unique_nodes[node_id].score is None
                        or hybrid_score > float(
                            unique_nodes[node_id].score
                        )
                    )
                ):

                    unique_nodes[node_id] = result

                unique_documents[node_id]["matches"].append({

                    "query": query,

                    "rank": int(rank),

                    "score": hybrid_score,

                    "hybrid_score": hybrid_score
                })

        documents = list(unique_documents.values())

        # Optional: one final rerank over unique nodes for the
        # primary user query. Avoids N serial CPU passes.
        if use_reranking and unique_nodes:

            primary_query = queries[0]
            candidate_nodes = list(unique_nodes.values())

            print(
                f"\nFinal rerank of {len(candidate_nodes)} "
                f"unique nodes for: {primary_query}"
            )

            previous_top_n = self.reranker.top_n

            # Keep all unique docs; only reorder by relevance.
            self.reranker.top_n = len(candidate_nodes)

            try:

                reranked_nodes = self.rerank(
                    query=primary_query,
                    nodes=candidate_nodes
                )

            finally:

                self.reranker.top_n = previous_top_n

            ordered_documents = []

            for rank, result in enumerate(
                reranked_nodes,
                start=1
            ):

                node_id = result.node.node_id
                document = unique_documents[node_id]
                score = (
                    float(result.score)
                    if result.score is not None
                    else None
                )

                document["matches"].append({

                    "query": primary_query,

                    "rank": int(rank),

                    "score": score,

                    "hybrid_score": (
                        float(result.node.metadata[
                            "retrieval_score"
                        ])
                        if result.node.metadata.get(
                            "retrieval_score"
                        ) is not None
                        else None
                    )
                })

                ordered_documents.append(document)

            documents = ordered_documents

        elapsed = time.perf_counter() - start_time

        print(
            f"\nTotal unique documents: {len(documents)}"
        )

        print(
            f"Parallel multi-query latency: "
            f"{elapsed:.3f} seconds"
        )

        return documents


    # --------------------------------------------------
    # STEP 13: INTERACTIVE TESTING
    # --------------------------------------------------

    def run(self):

        print(
            "\n========== HYBRID SEARCH READY =========="
        )

        print(
            "Enter a query or type 'exit' to stop."
        )

        while True:

            query = input(
                "\nAsk a question: "
            ).strip()

            if query.lower() in ["exit", "quit"]:

                print("\nExiting retrieval pipeline")

                break

            if not query:

                continue

            try:

                results = self.retrieve(

                    query=query,

                    use_reranking=True,

                    verbose=True
                )

                self._display_results(

                    results,

                    title="AFTER CROSS-ENCODER RERANKING"
                )

            except Exception as error:

                print(
                    f"\nRetrieval failed: {error}"
                )

    



# # --------------------------------------------------
# # MAIN
# # --------------------------------------------------

# if __name__ == "__main__":

#     pipeline = RetrievalPipeline()

#     pipeline.run()
