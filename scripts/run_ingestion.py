"""
Standalone manual ingestion runner.

NOT wired into the live conversational graph's process — rag_node does its
own lazy in-process ingestion on first use (see
app/services/llamaindex/rag_engine.py:get_or_build_vector_index()). This
script is for manually inspecting what ingestion produces (chunk count,
metadata, pruning behavior) independent of a chat session.

Uses RAG_DOCS_PATH from .env if set (defaults to ./docs, which holds the
Neat / Poly / Crestron device SOPs). Falls back to two hardcoded dummy
documents if RAG_DOCS_PATH is unset.
"""
import logging
import sys
from pathlib import Path

if sys.stdout.encoding and sys.stdout.encoding.lower() != "utf-8":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from llama_index.core import Document, SimpleDirectoryReader

from app.config.settings import settings
from app.services.llamaindex.ingestion_engine import IngestionPipelineDemo

logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")
logger = logging.getLogger("run_ingestion")


def load_dummy_docs():
    return [
        Document(
            text=(
                "National Family Health Survey (NFHS-5) reports that the stunting rate among "
                "children under five years in India has decreased from 38.4% in NFHS-4 to 35.5% "
                "in NFHS-5. However, wasting levels have remained relatively stagnant, moving "
                "from 21.0% to 19.3%. Bihar, one of the most populated states, showed high prevalence "
                "of stunting at 42.9%, followed closely by Uttar Pradesh at 39.7%."
            ),
            metadata={
                "file_name": "nfhs_5_summary.pdf",
                "page_label": "12",
                "dataset_title": "National Family Health Survey 5",
                "released_year": "2021",
                "description_notes": "A very long supplementary metadata field to demonstrate the robustness of the metadata pruning function before chunking is initiated." * 15,
            },
        ),
        Document(
            text=(
                "Jal Jeevan Mission (JJM), launched in August 2019, aims to provide safe and adequate "
                "drinking water through individual household tap connections by 2024 to all households "
                "in rural India. Goa and Telangana became the first states to achieve 100% tap water coverage, "
                "with Bihar progressing rapidly and achieving over 96% coverage by the end of 2022."
            ),
            metadata={
                "file_name": "jjm_report_2023.pdf",
                "page_label": "5",
                "dataset_title": "Jal Jeevan Mission Dashboard",
                "released_year": "2023",
            },
        ),
    ]


def main():
    print("\n--- Starting Ingestion Pipeline (Vector-Only) ---\n")

    if settings.rag_docs_path:
        print(f"RAG_DOCS_PATH set — loading documents from: {settings.rag_docs_path}")
        documents = SimpleDirectoryReader(input_dir=settings.rag_docs_path).load_data()
    else:
        print("RAG_DOCS_PATH not set — using built-in dummy documents.")
        documents = load_dummy_docs()

    pipeline_demo = IngestionPipelineDemo(chunk_size=512, chunk_overlap=64)
    processed_nodes = pipeline_demo.run(documents)

    print("\n--- INGESTION RESULTS ---")
    print(f"Source documents: {len(documents)}")
    print(f"Total Chunks Generated: {len(processed_nodes)}")
    for idx, node in enumerate(processed_nodes):
        print(f"\n[Chunk {idx + 1}] ID: {node.node_id}")
        print(f"Metadata: {node.metadata}")
        print(f"Content: {node.get_content()[:200]}...")
        print("-" * 50)


if __name__ == "__main__":
    main()
