
import os

from pathlib import Path
from uuid import uuid5, NAMESPACE_URL

from dotenv import load_dotenv

from llama_index.core import (
    SimpleDirectoryReader,
    StorageContext,
    VectorStoreIndex,
    Settings,
    Document
)

from llama_index.core.node_parser import MarkdownNodeParser

from llama_index.vector_stores.qdrant import QdrantVectorStore

from llama_index.embeddings.openai import OpenAIEmbedding

from qdrant_client import QdrantClient, models

load_dotenv(".env")

from src.config import (
    EMBEDDING_MODEL,
    EMBEDDING_DIMENSION,
    COLLECTION_NAME,
    DENSE_VECTOR_NAME,
    SPARSE_VECTOR_NAME,
    SPARSE_MODEL,
    BATCH_SIZE
)


class IngestionPipeline:

    def __init__(self, recreate_collection=False):

        # --------------------------------------------------
        # CONFIGURATION
        # --------------------------------------------------

        # Include table docs plus business rules,
        # relationships, and SQL pattern guides.
        self.dataset_path = Path(
            "dataset/chinook_rag_markdown"
        )

        self.collection_name = COLLECTION_NAME

        self.embedding_dimension = EMBEDDING_DIMENSION

        self.dense_vector_name = DENSE_VECTOR_NAME

        self.sparse_vector_name = SPARSE_VECTOR_NAME

        self.sparse_model = SPARSE_MODEL

        self.recreate_collection = recreate_collection

        self.documents = []

        self.nodes = []

        self.index = None

        # Initialize dense embedding model
        self.embed_model = self._initialize_embedding_model()

        # Initialize Qdrant
        self.client = self._initialize_qdrant()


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
            dimensions=self.embedding_dimension,
            api_key=api_key
        )

        Settings.embed_model = embed_model

        print("\nEmbedding model initialized")

        print(f"Model: {EMBEDDING_MODEL}")

        print(
            f"Dimensions: "
            f"{self.embedding_dimension}"
        )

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

        # Verify connection
        client.get_collections()

        print("\nQdrant connection initialized")

        return client


    # --------------------------------------------------
    # STEP 3: LOAD MARKDOWN DOCUMENTS
    # --------------------------------------------------

    def _load_documents(self):

        if not self.dataset_path.exists():

            raise FileNotFoundError(
                f"Dataset directory not found: "
                f"{self.dataset_path}"
            )

        documents = []

        # Read raw Markdown to preserve headings,
        # tables, column names and relationships
        markdown_files = sorted(
            self.dataset_path.rglob("*.md")
        )

        for file_path in markdown_files:

            # Skip corpus README; keep schema/business docs.
            if file_path.name.lower() == "readme.md":
                continue

            text = file_path.read_text(
                encoding="utf-8-sig"
            )

            if not text.strip():
                continue

            relative_path = file_path.relative_to(
                self.dataset_path
            ).as_posix()

            # Table docs keep the table stem; guide docs
            # use a stable non-table label for metadata.
            if file_path.parent.name == "tables":
                table_name = file_path.stem
            else:
                table_name = file_path.stem

            document = Document(
                text=text,

                id_=str(
                    uuid5(
                        NAMESPACE_URL,
                        relative_path
                    )
                ),

                metadata={
                    "file_name": file_path.name,
                    "file_path": str(file_path),
                    "table_name": table_name
                },

                excluded_embed_metadata_keys=[
                    "file_path"
                ],

                excluded_llm_metadata_keys=[
                    "file_path"
                ]
            )

            documents.append(document)

        if not documents:

            raise ValueError(
                "No Markdown documents found"
            )

        print(
            f"\nDocuments loaded: "
            f"{len(documents)}"
        )

        return documents


    # --------------------------------------------------
    # STEP 4: GENERATE STABLE NODE IDS
    # --------------------------------------------------

    @staticmethod
    def _generate_node_id(index, document):

        return str(
            uuid5(
                NAMESPACE_URL,
                f"{document.id_}:{index}"
            )
        )


    # --------------------------------------------------
    # STEP 5: PARSE MARKDOWN DOCUMENTS
    # --------------------------------------------------

    def _parse_documents(self):

        parser = MarkdownNodeParser(
            include_metadata=True,

            include_prev_next_rel=True,

            id_func=self._generate_node_id
        )

        nodes = parser.get_nodes_from_documents(
            self.documents,
            show_progress=True
        )

        if not nodes:

            raise ValueError(
                "No nodes generated from documents"
            )

        print(f"\nNodes created: {len(nodes)}")

        return nodes


    # --------------------------------------------------
    # STEP 6: VALIDATE EXISTING COLLECTION
    # --------------------------------------------------

    def _validate_collection(self):

        collection_info = self.client.get_collection(
            collection_name=self.collection_name
        )

        params = collection_info.config.params

        dense_vectors = params.vectors

        sparse_vectors = params.sparse_vectors or {}

        # Validate dense vector name
        if (
            not isinstance(dense_vectors, dict)
            or self.dense_vector_name not in dense_vectors
        ):

            raise ValueError(
                "Required dense vector is missing"
            )

        dense_config = dense_vectors[
            self.dense_vector_name
        ]

        # Validate embedding dimensions
        if dense_config.size != self.embedding_dimension:

            raise ValueError(
                f"Embedding dimension mismatch. "
                f"Expected: {self.embedding_dimension}, "
                f"Found: {dense_config.size}"
            )

        # Validate distance metric
        if dense_config.distance != models.Distance.COSINE:

            raise ValueError(
                "Collection must use cosine similarity"
            )

        # Validate sparse vector name
        if self.sparse_vector_name not in sparse_vectors:

            raise ValueError(
                "Required sparse vector is missing"
            )

        sparse_config = sparse_vectors[
            self.sparse_vector_name
        ]

        # Validate BM25 IDF modifier
        if sparse_config.modifier != models.Modifier.IDF:

            raise ValueError(
                "BM25 IDF modifier is missing. "
                "Rebuild the collection using "
                "recreate_collection=True"
            )

        print(
            "\nExisting collection validation successful"
        )


    # --------------------------------------------------
    # STEP 7: CREATE OR REUSE QDRANT COLLECTION
    # --------------------------------------------------

    def _create_collection(self):

        collection_exists = self.client.collection_exists(
            collection_name=self.collection_name
        )

        # Delete collection only when explicitly requested
        if collection_exists and self.recreate_collection:

            print(
                f"\nDeleting existing collection: "
                f"{self.collection_name}"
            )

            self.client.delete_collection(
                collection_name=self.collection_name
            )

            collection_exists = False

        # Reuse compatible collection
        if collection_exists:

            print(
                f"\nCollection '{self.collection_name}' "
                "already exists"
            )

            self._validate_collection()

            return

        # Create hybrid collection
        self.client.create_collection(

            collection_name=self.collection_name,

            # Dense vector configuration
            vectors_config={

                self.dense_vector_name: models.VectorParams(

                    size=self.embedding_dimension,

                    distance=models.Distance.COSINE
                )
            },

            # Sparse vector configuration
            sparse_vectors_config={

                self.sparse_vector_name: models.SparseVectorParams(

                    modifier=models.Modifier.IDF,

                    index=models.SparseIndexParams(
                        on_disk=False
                    )
                )
            }
        )

        print(
            f"\nCollection '{self.collection_name}' "
            "created with hybrid search support"
        )


    # --------------------------------------------------
    # STEP 8: CREATE HYBRID VECTOR STORE
    # --------------------------------------------------

    def _create_vector_store(self):

        vector_store = QdrantVectorStore(

            client=self.client,

            collection_name=self.collection_name,

            # Enable dense + sparse indexing
            enable_hybrid=True,

            # BM25 sparse embedding model
            fastembed_sparse_model=self.sparse_model,

            # Explicit named vectors
            dense_vector_name=self.dense_vector_name,

            sparse_vector_name=self.sparse_vector_name,

            batch_size=BATCH_SIZE
        )

        print(
            "\nHybrid Qdrant vector store initialized"
        )

        return vector_store


    # --------------------------------------------------
    # STEP 9: CREATE VECTOR INDEX
    # --------------------------------------------------

    def _create_vector_index(self):

        vector_store = self._create_vector_store()

        storage_context = StorageContext.from_defaults(
            vector_store=vector_store
        )

        # LlamaIndex generates dense and sparse vectors
        # and uploads them to Qdrant
        index = VectorStoreIndex(

            nodes=self.nodes,

            storage_context=storage_context,

            embed_model=self.embed_model,

            show_progress=True
        )

        print(
            "\nDocuments successfully indexed in Qdrant"
        )

        return index


    # --------------------------------------------------
    # STEP 10: VERIFY INGESTION
    # --------------------------------------------------

    def _verify_ingestion(self):

        collection_info = self.client.get_collection(
            collection_name=self.collection_name
        )

        params = collection_info.config.params

        print(
            "\n========== VECTOR CONFIGURATION =========="
        )

        print("\nDense configuration:")

        print(params.vectors)

        print("\nSparse configuration:")

        print(params.sparse_vectors)

        count = self.client.count(
            collection_name=self.collection_name,
            exact=True
        ).count

        print(
            f"\nTotal indexed points: {count}"
        )

        if count == 0:

            raise RuntimeError(
                "Ingestion failed: no points found"
            )

        # Inspect an actual stored point
        points, _ = self.client.scroll(

            collection_name=self.collection_name,

            limit=1,

            with_vectors=True,

            with_payload=True
        )

        if not points:

            raise RuntimeError(
                "Could not retrieve an indexed point"
            )

        point = points[0]

        stored_vectors = point.vector

        if not isinstance(stored_vectors, dict):

            raise RuntimeError(
                "Expected named dense and sparse vectors"
            )

        # Verify both vector types exist
        if (
            self.dense_vector_name not in stored_vectors

            or self.sparse_vector_name not in stored_vectors
        ):

            raise RuntimeError(
                "Dense or sparse vector is missing"
            )

        dense_vector = stored_vectors[
            self.dense_vector_name
        ]

        sparse_vector = stored_vectors[
            self.sparse_vector_name
        ]

        if len(dense_vector) != self.embedding_dimension:

            raise RuntimeError(
                "Stored dense vector dimension mismatch"
            )

        print("\nStored vector names:")

        print(list(stored_vectors.keys()))

        print("\nDense vector dimensions:")

        print(len(dense_vector))

        print("\nFirst 5 dense vector values:")

        print(dense_vector[:5])

        print("\nSparse vector indices:")

        print(sparse_vector.indices[:10])

        print("\nSparse vector values:")

        print(sparse_vector.values[:10])

        print("\nSample payload:")

        print(point.payload)

        print(
            "\nHybrid ingestion verification successful!"
        )


    # --------------------------------------------------
    # STEP 11: RUN COMPLETE INGESTION PIPELINE
    # --------------------------------------------------

    def run(self):

        print(
            "\n========== STARTING INGESTION =========="
        )

        # Load documents
        self.documents = self._load_documents()

        # Generate nodes
        self.nodes = self._parse_documents()

        # Verify embedding dimension before collection changes
        sample_embedding = self.embed_model.get_text_embedding(
            "Embedding dimension validation"
        )

        if len(sample_embedding) != self.embedding_dimension:

            raise ValueError(
                "Embedding model dimension does not match "
                "configured Qdrant dimension"
            )

        # Create or reuse collection
        self._create_collection()

        # Generate embeddings and upload nodes
        self.index = self._create_vector_index()

        # Verify collection and stored vectors
        self._verify_ingestion()

        print(
            "\n========== INGESTION SUMMARY =========="
        )

        print(f"Collection: {self.collection_name}")

        print(f"Documents: {len(self.documents)}")

        print(f"Nodes: {len(self.nodes)}")

        print("\nIngestion completed successfully!")

        return self.index


# --------------------------------------------------
# MAIN
# --------------------------------------------------

if __name__ == "__main__":

    import argparse

    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--recreate",
        action="store_true",
        help="Delete and rebuild the existing collection"
    )

    args = parser.parse_args()

    pipeline = IngestionPipeline(
        recreate_collection=args.recreate
    )

    pipeline.run()
