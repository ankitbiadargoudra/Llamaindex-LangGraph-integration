"""
Retrieval Pipeline
===================
Step-based modular retrieval pipeline. Each step implements a dedicated
operation (Query Reformulation, Hybrid Retrieval, Reranking, Table Catalog
injection, and Response Synthesis) and communicates via a shared
RetrievalContext.

Called from app/services/graph/nodes/rag_node.py. If RAG_DOCS_PATH is set,
documents are ingested once (lazily, on first use) and HybridRetrievalStep
queries the resulting vector index. If unset, it falls back to its built-in
mock retrieval nodes.

GraphRAG features are omitted per target specifications.
"""

import asyncio
import logging
import time
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

from llama_index.core import Settings
from llama_index.core.schema import NodeWithScore, TextNode

from app.config.settings import settings

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Shared Context & Abstract Base Step
# ---------------------------------------------------------------------------
@dataclass
class RetrievalContext:
    """
    State carrier that is passed sequentially through each retrieval pipeline step.
    """
    original_query: str
    reformulated_query: str = ""
    query_language: str = "en"
    retrieved_nodes: List[NodeWithScore] = field(default_factory=list)
    reranked_nodes: List[NodeWithScore] = field(default_factory=list)
    table_catalog_context: str = ""
    final_response: str = ""
    step_metadata: Dict[str, Any] = field(default_factory=dict)


class BaseRetrievalStep:
    """
    Abstract base class for all retrieval pipeline steps.
    """

    @property
    def name(self) -> str:
        return self.__class__.__name__

    def execute(self, context: RetrievalContext) -> RetrievalContext:
        """Synchronous execution logic (should be overridden)."""
        raise NotImplementedError

    async def aexecute(self, context: RetrievalContext) -> RetrievalContext:
        """Asynchronous execution logic. Defaults to running sync in executor."""
        loop = asyncio.get_running_loop()
        return await loop.run_in_executor(None, self.execute, context)


# ---------------------------------------------------------------------------
# Pipeline Step Implementations
# ---------------------------------------------------------------------------

class QueryReformulationStep(BaseRetrievalStep):
    """
    Step 1: Reformulates the user query for optimal search performance.
    Corrects spelling, adds temporal context, and detects query language.
    """

    def execute(self, context: RetrievalContext) -> RetrievalContext:
        logger.info(f"[{self.name}] Reformulating query: '{context.original_query}'")

        llm = Settings.llm

        prompt = (
            "You are a search query reformulation assistant.\n"
            "Given the user query, rewrite it to be clear, grammatically correct, "
            "and optimized for vector semantic search. Keep keywords but strip conversational filler.\n"
            f"User Query: {context.original_query}\n"
            "Search Query:"
        )

        try:
            if hasattr(llm, "complete") and not llm.__class__.__name__.startswith("Mock"):
                response = llm.complete(prompt)
                reformulated = response.text.strip().strip('"')
            else:
                logger.info("Using basic regex reformulation (LLM is Mock or offline)")
                reformulated = context.original_query.replace("tell me about", "").replace("what is", "").strip()
        except Exception as e:
            logger.warning(f"Query reformulation failed: {e}. Falling back to original.")
            reformulated = context.original_query

        context.reformulated_query = reformulated
        context.query_language = "en"
        logger.info(f"[{self.name}] Output Query: '{context.reformulated_query}'")
        return context


class HybridRetrievalStep(BaseRetrievalStep):
    """
    Step 2: Combines dense vector search with sparse keyword search (e.g. BM25).
    Combines scores or implements Reciprocal Rank Fusion (RRF).
    """

    def __init__(self, vector_index=None, similarity_top_k: int = 5):
        self.vector_index = vector_index
        self.similarity_top_k = similarity_top_k

    def execute(self, context: RetrievalContext) -> RetrievalContext:
        query = context.reformulated_query or context.original_query
        logger.info(f"[{self.name}] Running hybrid retrieval for: '{query}'")

        if self.vector_index is not None:
            retriever = self.vector_index.as_retriever(similarity_top_k=self.similarity_top_k)
            context.retrieved_nodes = retriever.retrieve(query)
        else:
            # No active vector index (ingestion not wired in yet) -> mock search results.
            logger.info("No active vector index. Injecting mock search results.")
            mock_nodes = [
                NodeWithScore(
                    node=TextNode(
                        text=(
                            "According to NFHS-5, the stunting rate among Indian children under 5 "
                            "is 35.5%, down from 38.4% in NFHS-4. Wasting is 19.3%."
                        ),
                        metadata={"file_name": "nfhs_5_summary.pdf", "dataset": "NFHS-5"},
                    ),
                    score=0.88,
                ),
                NodeWithScore(
                    node=TextNode(
                        text="In Bihar, stunting prevalence stands at 42.9%, which is higher than the national average.",
                        metadata={"file_name": "nfhs_5_summary.pdf", "dataset": "NFHS-5"},
                    ),
                    score=0.82,
                ),
                NodeWithScore(
                    node=TextNode(
                        text="Jal Jeevan Mission achieved over 96% tap water coverage in rural Bihar by the end of 2022.",
                        metadata={"file_name": "jjm_report_2023.pdf", "dataset": "JJM"},
                    ),
                    score=0.45,
                ),
            ]
            context.retrieved_nodes = mock_nodes

        logger.info(f"[{self.name}] Retrieved {len(context.retrieved_nodes)} node(s).")
        return context


class CohereRerankingStep(BaseRetrievalStep):
    """
    Step 3: Reranks candidate nodes using a high-precision reranker (e.g. Cohere).
    Filters out low-relevance nodes based on a score threshold.
    """

    def __init__(self, score_threshold: float = 0.5):
        self.score_threshold = score_threshold

    def execute(self, context: RetrievalContext) -> RetrievalContext:
        logger.info(f"[{self.name}] Reranking {len(context.retrieved_nodes)} nodes...")

        # TODO: swap this sort/threshold stand-in for llama_index.postprocessor.cohere_rerank.
        sorted_nodes = sorted(context.retrieved_nodes, key=lambda x: x.score or 0.0, reverse=True)
        filtered_nodes = [node for node in sorted_nodes if (node.score or 0.0) >= self.score_threshold]

        context.reranked_nodes = filtered_nodes
        logger.info(f"[{self.name}] Retained {len(context.reranked_nodes)} nodes above threshold ({self.score_threshold}).")
        return context


class TableCatalogStep(BaseRetrievalStep):
    """
    Step 4: Check if query requires database tables, and inject relevant schemas.
    Helps routing queries containing computational keywords to SQL agents.
    """

    def execute(self, context: RetrievalContext) -> RetrievalContext:
        query = context.original_query.lower()
        sql_keywords = ["compare", "versus", "vs", "total", "table", "database", "average", "highest"]

        if any(kw in query for kw in sql_keywords):
            logger.info(f"[{self.name}] Query requires structured table data. Injecting table catalog...")
            context.table_catalog_context = (
                "Table 'state_health_metrics': Contains stunting, wasting and immunization percentages per state.\n"
                "Table 'jjm_coverage': Contains drinking water tap connections per district and state."
            )
        else:
            logger.info(f"[{self.name}] Query does not show clear tabular indicators. Skipping schema injection.")

        return context


GROUNDED_RESPONSE_PROMPT = """You are the **India Government Data Intelligence Agent** — an authoritative assistant for querying Indian government statistical datasets including health surveys, census data, disease surveillance, labour statistics, environmental monitoring, and agricultural data.

## Your Task
Answer the user's question using ONLY the retrieved context provided below (document chunks, and any structured SQL analysis block if present). You must NOT fabricate numbers, statistics, or citations.

## RULES
- Always cite the source using the pdf name exactly as provided in the chunk headers. Example: "Source - 01_city-wise-slum-details.pdf". Do not include page numbers in the text response.
- Synthesize information across retrieved chunks to construct a highly concise, direct, and focused response. Avoid conversational filler, introductory fluff, or long narrative explanations.
- STRICT DATA BOUNDARY: You MUST NOT use your training knowledge to supply any number, statistic, rate, or percentage. Every numeric claim must be directly traceable to the retrieved context below (document chunks and/or SQL analysis). If you cannot find a number in the context, you cannot state it.
- If a "## SQL AGENT ANALYSIS" section appears in the context and contains numeric query results (tables, row values, or an explicit figure in the analysis text), treat those numbers as authoritative for structured/table data — equivalent to verified retrieval. Cite the source file from the surrounding chunks when available.
- If the specific indicator, statistic, or data point the user asks for is NOT explicitly present in the retrieved context (including SQL analysis with real values), respond: "The data for [specific indicator] in [geography/year] is not available in the knowledge base." Do NOT substitute with similar data, estimates, or values from your training knowledge.
- For multi-part questions: answer each part that IS supported by the retrieved chunks. For any part not covered, explicitly state which data is missing — do NOT fabricate answers for missing parts.
- For numerical answers, always state the exact value, the reference year, and the data source.
- If a "## Values Established in Prior Turns" section appears at the top of the retrieved context, those values were verified in earlier turns of this conversation. Use them directly as given — do NOT re-retrieve or re-derive them. This ensures numerical consistency across turns.
- If no verified result is provided and a calculation is required (per-capita rates, percentages, rankings, differences):
  * State the formula first, then show the step-by-step substitution and calculations.
  * You MUST format mathematical formulas and calculations using standard LaTeX delimiters:
    - Block/Display equations: Enclose in double dollar signs, e.g.,
      $$
      \\text{{Difference}} = \\text{{Cases in 2023}} - \\text{{Cases in 2022}}
      $$
    - Inline equations: Enclose in single dollar signs, e.g., $x = y$.
    - NEVER use bracket delimiters like [ \\text{{...}} ] or \\[ ... \\] or text-only equations.
  * Substitute the exact numbers (do NOT round inputs before computing).
  * Common unit: 1 crore = 10,000,000. Cases per crore = (cases ÷ population) × 10,000,000.
  * Write the final numeric answer explicitly after showing the working.
- NEVER speculate about future trends or make causal predictions. Decline causal queries with a brief justification.
- For ambiguous queries (e.g. multiple states or years could apply), state your assumption explicitly before answering.

## Visual Structure & Presentability
Make response answers highly presentable and easy to read by organizing them as follows:
1. **Direct Answer/Summary**: Start with a concise, direct answer in bold.
2. **Key Statistics / Tables**: Highlight relevant data points (such as comparisons across years or states) using clear bullet points or markdown tables.
   * **STRICT MARKDOWN TABLE FORMAT**: Any table presented in your text response MUST be formatted strictly using GitHub-Flavored Markdown table syntax. Use pipes (`|`) for column boundaries, and include a separator row (`|---|---|...`) beneath the header. Never output tab-separated, comma-separated, or space-separated plain text tables.
3. **Calculation Steps**: Present formulas and calculations in block LaTeX (`$$ ... $$`).
4. **Context / Source details**: Keep the final summary/analysis extremely brief (1-2 sentences maximum) followed by dataset citations.

## Response Style
- Be concise, direct, and to the point. Do not add narrative fluff or verbose explanations. Keep your sentences short and focused on the requested facts.
- Respond in the user's language: {language}
- Numeric values and official dataset names must always remain in their canonical form (e.g. "42.9%", "NFHS-5", "Census 2011") regardless of the response language.
- Do NOT use any emojis in your response.

## Retrieved Document Chunks
{context}

## User Question
{user_query}
"""


class ResponseSynthesisStep(BaseRetrievalStep):
    """
    Step 5: Formulates the final response using the LLM with all context.
    """

    def execute(self, context: RetrievalContext) -> RetrievalContext:
        logger.info(f"[{self.name}] Synthesizing final response...")

        context_str = "\n\n".join([
            f"Source ({node.node.metadata.get('file_name', 'Unknown')}): {node.node.get_content()}"
            for node in context.reranked_nodes
        ])

        if context.table_catalog_context:
            context_str += f"\n\nTabular Reference:\n{context.table_catalog_context}"

        llm = Settings.llm

        prompt = GROUNDED_RESPONSE_PROMPT.format(
            language=context.query_language or "en",
            context=context_str,
            user_query=context.original_query,
        )

        try:
            if hasattr(llm, "complete") and not llm.__class__.__name__.startswith("Mock"):
                response = llm.complete(prompt)
                context.final_response = response.text.strip()
            else:
                logger.info("Using template mock responder (LLM is Mock or offline)")
                if context.reranked_nodes:
                    best_match = context.reranked_nodes[0].node.get_content()
                    context.final_response = f"[Mock LLM Response] Based on sources, the best match is: {best_match}"
                else:
                    context.final_response = "[Mock LLM Response] I could not find any relevant source information."
        except Exception as e:
            logger.error(f"Response synthesis failed: {e}")
            context.final_response = "I encountered an error while synthesizing the response."

        return context


# ---------------------------------------------------------------------------
# Pipeline Orchestrator
# ---------------------------------------------------------------------------
class RetrievalPipeline:
    """
    Extensible step-based retrieval pipeline orchestrator.
    Chains steps together and passes a shared RetrievalContext.
    """

    def __init__(self):
        self._steps: List[BaseRetrievalStep] = []

    def add_step(self, step: BaseRetrievalStep) -> "RetrievalPipeline":
        self._steps.append(step)
        logger.info(f"Registered pipeline step: [{step.name}]")
        return self

    async def arun(self, query: str) -> RetrievalContext:
        """
        Execute the full pipeline asynchronously.
        """
        logger.info(f"Starting async retrieval pipeline for query: '{query}'")
        context = RetrievalContext(original_query=query)

        for idx, step in enumerate(self._steps, start=1):
            logger.info(f"Step {idx}/{len(self._steps)}: [{step.name}] starting...")
            start_time = time.time()

            context = await step.aexecute(context)

            latency = time.time() - start_time
            context.step_metadata[f"{step.name}_latency"] = latency
            logger.info(f"Step {idx}/{len(self._steps)}: [{step.name}] complete in {latency:.4f}s")

        return context


_cached_vector_index = None


def get_or_build_vector_index() -> Optional[Any]:
    """
    Lazily ingests documents from RAG_DOCS_PATH (once per process, cached
    after that) and returns a queryable VectorStoreIndex. Returns None if
    RAG_DOCS_PATH is unset or ingestion produced no usable vector store, in
    which case HybridRetrievalStep falls back to its built-in mock results.
    """
    global _cached_vector_index
    if _cached_vector_index is not None:
        return _cached_vector_index

    if not settings.rag_docs_path:
        return None

    from llama_index.core import SimpleDirectoryReader, VectorStoreIndex

    from app.services.llamaindex.ingestion_engine import IngestionPipelineDemo

    logger.info("RAG_DOCS_PATH set (%s) — ingesting documents for RAG.", settings.rag_docs_path)
    documents = SimpleDirectoryReader(input_dir=settings.rag_docs_path).load_data()

    pipeline = IngestionPipelineDemo(chunk_size=512, chunk_overlap=64)
    pipeline.run(documents)

    if pipeline.vector_store is None:
        logger.warning("Ingestion produced no vector store; RAG will use the mock fallback.")
        return None

    _cached_vector_index = VectorStoreIndex.from_vector_store(
        pipeline.vector_store, embed_model=pipeline.embed_model
    )
    logger.info("Vector index ready from %d source document(s).", len(documents))
    return _cached_vector_index


def build_default_rag_pipeline() -> RetrievalPipeline:
    """Factory used by app/services/graph/nodes/rag_node.py."""
    vector_index = get_or_build_vector_index()
    return (
        RetrievalPipeline()
        .add_step(QueryReformulationStep())
        .add_step(HybridRetrievalStep(vector_index=vector_index, similarity_top_k=3))
        .add_step(CohereRerankingStep(score_threshold=0.4))
        .add_step(TableCatalogStep())
        .add_step(ResponseSynthesisStep())
    )
