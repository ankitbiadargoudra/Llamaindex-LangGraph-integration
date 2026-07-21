"""
Ingestion Pipeline (Vector-Only)
================================
LlamaIndex Ingestion Pipeline: sentence-based chunking, embedding, metadata
length budget protection, and storage into a vector database (defaulting to
Qdrant In-Memory).

This is NOT wired into the live conversational graph yet. It is invoked
manually via scripts/run_ingestion.py once real document paths are supplied
(see RAG_DOCS_PATH in app/config/settings.py).

GraphRAG features are omitted per target specifications.
"""

import logging
from typing import List

from llama_index.core import Document
from llama_index.core.ingestion import IngestionCache, IngestionPipeline
from llama_index.core.node_parser import SentenceSplitter
from llama_index.core.schema import BaseNode

from app.services.llm.llm_factory import configure_llama_index

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Metadata Budget Protection (Critical production reliability logic)
# ---------------------------------------------------------------------------
def fit_metadata_to_chunk_budget(nodes: List[BaseNode], chunk_size: int, reserve_ratio: float = 0.5):
    """
    Ensure the metadata prepended to each node does not exceed the chunk size.
    LlamaIndex will raise 'Metadata length is longer than chunk size' errors if
    metadata string size is too large. This method dynamically prunes metadata key-values.
    """
    max_metadata_chars = int(chunk_size * reserve_ratio * 4)  # Approx characters from token count

    for node in nodes:
        meta_str = node.get_metadata_str()
        if len(meta_str) > max_metadata_chars:
            logger.warning(f"Node {node.node_id} metadata too long ({len(meta_str)} chars). Pruning keys...")
            original_meta = dict(node.metadata)

            essential_keys = {"file_name", "page_label", "sheet_name", "table_name"}
            pruned_meta = {k: v for k, v in original_meta.items() if k in essential_keys}

            for k, v in original_meta.items():
                if k not in pruned_meta:
                    current_test = node.metadata.copy()
                    current_test.update(pruned_meta)
                    current_test[k] = v
                    node.metadata = current_test
                    if len(node.get_metadata_str()) <= max_metadata_chars:
                        pruned_meta[k] = v
                    else:
                        break

            node.metadata = pruned_meta
            logger.info(f"Pruned metadata from {len(original_meta)} keys to {len(node.metadata)} keys.")


# ---------------------------------------------------------------------------
# Modular Ingestion Pipeline Wrapper
# ---------------------------------------------------------------------------
class IngestionPipelineDemo:
    """
    Orchestrates chunking, embedding generation, and vector store upload.
    Uses in-memory Qdrant as default vector database.
    """

    def __init__(self, vector_store=None, chunk_size: int = 512, chunk_overlap: int = 64):
        self.chunk_size = chunk_size
        self.chunk_overlap = chunk_overlap

        self.llm, self.embed_model = configure_llama_index()

        self.splitter = SentenceSplitter(
            chunk_size=self.chunk_size,
            chunk_overlap=self.chunk_overlap,
        )

        self.transformations = [
            self.splitter,
            self.embed_model,
        ]

        if vector_store is None:
            logger.info("Initializing in-memory Qdrant Vector Store...")
            try:
                import qdrant_client
                from llama_index.vector_stores.qdrant import QdrantVectorStore

                client = qdrant_client.QdrantClient(location=":memory:")
                self.vector_store = QdrantVectorStore(client=client, collection_name="demo_collection")
            except ImportError:
                logger.warning("qdrant-client not installed. Falling back to Simple Vector Store.")
                self.vector_store = None
        else:
            self.vector_store = vector_store

        self.pipeline = IngestionPipeline(
            transformations=self.transformations,
            vector_store=self.vector_store,
            cache=IngestionCache(),  # Stores hashes in-memory to prevent re-processing identical documents
        )

    def run(self, documents: List[Document], show_progress: bool = True) -> List[BaseNode]:
        """
        Run the ingestion pipeline on a list of raw documents.
        """
        if not documents:
            logger.warning("No documents provided to pipeline.")
            return []

        logger.info(f"Running ingestion on {len(documents)} document(s)...")

        try:
            fit_metadata_to_chunk_budget(documents, self.chunk_size)

            nodes = self.pipeline.run(
                documents=documents,
                show_progress=show_progress,
            )

            logger.info(f"Ingestion complete. Successfully stored {len(nodes)} chunks in the Vector Store.")
            return nodes

        except Exception as e:
            logger.error(f"Ingestion pipeline failed: {e}", exc_info=True)
            raise e
