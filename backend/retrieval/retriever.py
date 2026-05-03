"""
Retriever — query embedding, similarity search, result formatting.
"""
import logging
from typing import List, Dict, Any, Optional
import re
from rank_bm25 import BM25Okapi

from backend.config import TOP_K, DEFAULT_CHUNK_SIZE
from backend.ingestion.embedder import embed_text, embed_query
from backend.retrieval.vector_store import (
    query_collection,
    get_parent_chunks,
)

logger = logging.getLogger(__name__)


def retrieve(
    question: str,
    strategy: str = "fixed",
    chunk_size: int = DEFAULT_CHUNK_SIZE,
    top_k: int = TOP_K,
    document_filters: Optional[List[str]] = None,
) -> Dict[str, Any]:
    """
    Full retrieval pipeline:
      1. Embed the question
      2. Query ChromaDB
      3. Format results with scores and source info
      4. For hierarchical: fetch parent context
    
    Args:
        question: User's question
        strategy: Chunking strategy to query
        chunk_size: Chunk size (for fixed strategy collection)
        top_k: Number of results to retrieve
        document_filters: List of filenames to restrict the query to
    
    Returns:
        Dict with 'chunks' (list of result dicts) and 'query_embedding'
    """
    # 1. Embed the question using the model-appropriate query prefix
    query_embedding = embed_query(question)

    where_clause = None
    if document_filters:
        if len(document_filters) == 1:
            where_clause = {"filename": document_filters[0]}
        else:
            where_clause = {"filename": {"$in": document_filters}}

    # Fetch more chunks than we need for re-ranking
    fetch_k = top_k * 4
    results = query_collection(
        query_embedding=query_embedding,
        strategy=strategy,
        chunk_size=chunk_size if strategy == "fixed" else None,
        top_k=fetch_k,
        where=where_clause,
    )

    # 3. Format results
    chunks = []
    if results["ids"] and results["ids"][0]:
        for i in range(len(results["ids"][0])):
            chunk = {
                "id": results["ids"][0][i],
                "text": results["documents"][0][i],
                "metadata": results["metadatas"][0][i] if results["metadatas"] else {},
                "distance": results["distances"][0][i] if results["distances"] else None,
                "similarity": 1 - results["distances"][0][i]
                if results["distances"] and results["distances"][0]
                else None,
            }
            chunks.append(chunk)

    # 3b. True Hybrid Search via Reciprocal Rank Fusion (RRF)
    # Tokenize question for BM25
    def tokenize(text: str) -> List[str]:
        return [w.lower() for w in re.findall(r'\b[A-Za-z0-9]+\b', text) if len(w) > 2]
    
    tokenized_query = tokenize(question)
    
    if chunks and tokenized_query:
        # Build BM25 index on retrieved chunks
        tokenized_corpus = [tokenize(c["text"]) for c in chunks]
        bm25 = BM25Okapi(tokenized_corpus)
        bm25_scores = bm25.get_scores(tokenized_query)
        
        # Rank by Vector Similarity
        vector_ranked = sorted(enumerate(chunks), key=lambda x: x[1].get("similarity", 0), reverse=True)
        # Rank by BM25 Score
        bm25_ranked = sorted(enumerate(bm25_scores), key=lambda x: x[1], reverse=True)
        
        # Compute RRF
        rrf_k = 60
        rrf_scores = [0.0] * len(chunks)
        
        for rank, (idx, _) in enumerate(vector_ranked):
            rrf_scores[idx] += 1.0 / (rrf_k + rank + 1)
            
        for rank, (idx, _) in enumerate(bm25_ranked):
            # Normalize BM25 score influence (avoid giving zero-BM25 chunks high ranks)
            if bm25_scores[idx] > 0:
                rrf_scores[idx] += 1.0 / (rrf_k + rank + 1)
                
        # Assign RRF scores and re-sort
        for idx, c in enumerate(chunks):
            c["rrf_score"] = rrf_scores[idx]
            
        chunks.sort(key=lambda x: x.get("rrf_score", 0), reverse=True)
        
    # Slice to top_k using MMR (Maximal Marginal Relevance)
    # MMR balances relevance vs diversity to avoid redundant chunks
    chunks = _mmr_rerank(chunks, top_k=top_k, lambda_param=0.6)

    # 4. For hierarchical strategy, fetch parent context
    context_chunks = chunks  # default
    if strategy == "hierarchical" and chunks:
        metadatas = [c["metadata"] for c in chunks]
        parent_texts = get_parent_chunks(metadatas)
        if parent_texts:
            # Use parent texts as context (richer context for LLM)
            context_chunks = [
                {"text": pt, "metadata": {"type": "parent_context"}}
                for pt in parent_texts
            ]
        else:
            context_chunks = chunks

    return {
        "chunks": chunks,
        "context_chunks": context_chunks,
        "query_embedding": query_embedding,
        "strategy": strategy,
        "top_k": top_k,
    }


def _mmr_rerank(
    chunks: List[Dict[str, Any]],
    top_k: int,
    lambda_param: float = 0.6,
) -> List[Dict[str, Any]]:
    """
    Maximal Marginal Relevance re-ranking.
    Selects chunks that are both relevant AND diverse (low inter-chunk similarity).
    
    lambda_param: 0 = pure diversity, 1 = pure relevance. 0.6 is a good balance.
    """
    if not chunks or len(chunks) <= top_k:
        return chunks[:top_k]

    # Use RRF score as relevance proxy (or similarity if RRF unavailable)
    def get_relevance(c: Dict[str, Any]) -> float:
        return c.get("rrf_score", c.get("similarity", 0.0) or 0.0)

    def text_sim(a: str, b: str) -> float:
        """Fast Jaccard similarity between two chunk texts."""
        words_a = set(a.lower().split())
        words_b = set(b.lower().split())
        if not words_a or not words_b:
            return 0.0
        intersection = words_a & words_b
        union = words_a | words_b
        return len(intersection) / len(union)

    selected = []
    candidates = list(chunks)

    while len(selected) < top_k and candidates:
        if not selected:
            # First pick: highest relevance
            best = max(candidates, key=get_relevance)
        else:
            # Subsequent picks: balance relevance vs redundancy
            best = max(
                candidates,
                key=lambda c: (
                    lambda_param * get_relevance(c)
                    - (1 - lambda_param) * max(
                        text_sim(c["text"], s["text"]) for s in selected
                    )
                )
            )
        selected.append(best)
        candidates.remove(best)

    return selected


def format_context(retrieval_result: Dict[str, Any]) -> str:
    """
    Format retrieved chunks into a context string for the LLM prompt.
    """
    context_chunks = retrieval_result.get("context_chunks", retrieval_result["chunks"])

    if not context_chunks:
        return "No relevant context found."

    parts = []
    for i, chunk in enumerate(context_chunks):
        source = chunk.get("metadata", {}).get("filename", "Unknown source")
        text = chunk["text"]
        parts.append(f"[Source {i + 1}: {source}]\n{text}")

    return "\n\n---\n\n".join(parts)


def get_source_citations(retrieval_result: Dict[str, Any]) -> List[Dict[str, str]]:
    """
    Extract unique source citations from retrieval results.
    When the same file appears multiple times, keep only the highest-similarity entry.
    Includes the chunk text for frontend previews.
    """
    best: Dict[str, Dict] = {}  # filename -> best citation

    for chunk in retrieval_result["chunks"]:
        meta = chunk.get("metadata", {})
        filename = meta.get("filename", "Unknown")
        sim = chunk.get("similarity")

        if filename not in best or (sim is not None and (best[filename]["similarity"] or 0) < sim):
            best[filename] = {
                "source": filename,
                "chunk_index": meta.get("chunk_index", "?"),
                "similarity": round(sim, 4) if sim is not None else None,
                "text": chunk.get("text", ""),
            }

    # Sort by similarity descending
    return sorted(best.values(), key=lambda c: c["similarity"] or 0, reverse=True)
