"""
Benchmark metrics for evaluating retrieval quality.

Implements:
  - Recall@K: What fraction of relevant chunks appear in top-K results
  - MRR (Mean Reciprocal Rank): How high is the first relevant result
  - Average Similarity: Mean cosine similarity of retrieved chunks
  - Latency: End-to-end timing
"""
import time
from typing import List, Dict, Any, Optional, Set


def recall_at_k(
    relevant_ids: Set[str],
    retrieved_ids: List[str],
    k: int,
) -> float:
    """
    Compute Recall@K.
    
    Args:
        relevant_ids: Set of IDs that are considered relevant
        retrieved_ids: Ordered list of retrieved IDs
        k: Number of top results to consider
    
    Returns:
        Float between 0 and 1
    """
    if not relevant_ids:
        return 0.0
    top_k = set(retrieved_ids[:k])
    hits = relevant_ids.intersection(top_k)
    return len(hits) / len(relevant_ids)


def mean_reciprocal_rank(
    relevant_ids: Set[str],
    retrieved_ids: List[str],
) -> float:
    """
    Compute Mean Reciprocal Rank (MRR).
    
    The reciprocal rank of the first relevant result.
    
    Args:
        relevant_ids: Set of IDs that are considered relevant
        retrieved_ids: Ordered list of retrieved IDs
    
    Returns:
        Float between 0 and 1 (0 if no relevant result found)
    """
    for i, doc_id in enumerate(retrieved_ids):
        if doc_id in relevant_ids:
            return 1.0 / (i + 1)
    return 0.0


def average_similarity(distances: List[float]) -> float:
    """
    Compute average similarity from ChromaDB distances.
    ChromaDB cosine distance = 1 - cosine_similarity.
    
    Args:
        distances: List of cosine distances from ChromaDB
    
    Returns:
        Average cosine similarity (0 to 1)
    """
    if not distances:
        return 0.0
    similarities = [1.0 - d for d in distances]
    return sum(similarities) / len(similarities)


def chunk_coverage(
    retrieved_texts: List[str],
    reference_text: str,
) -> float:
    """
    Approximate chunk coverage: what fraction of the reference text's
    unique words appear in the retrieved chunks.
    
    Args:
        retrieved_texts: List of retrieved chunk texts
        reference_text: Ground truth text that should be covered
    
    Returns:
        Float between 0 and 1
    """
    if not reference_text.strip():
        return 0.0

    ref_words = set(reference_text.lower().split())
    retrieved_words = set()
    for text in retrieved_texts:
        retrieved_words.update(text.lower().split())

    if not ref_words:
        return 0.0
    return len(ref_words.intersection(retrieved_words)) / len(ref_words)


class Timer:
    """Context manager for measuring latency."""

    def __init__(self):
        self.elapsed_ms = 0
        self._start = None

    def __enter__(self):
        self._start = time.perf_counter()
        return self

    def __exit__(self, *args):
        self.elapsed_ms = (time.perf_counter() - self._start) * 1000


def compute_metrics(
    query_result: Dict[str, Any],
    relevant_ids: Optional[Set[str]] = None,
    reference_text: Optional[str] = None,
    latency_ms: float = 0,
) -> Dict[str, Any]:
    """
    Compute all metrics for a single query result.
    
    Args:
        query_result: Dict with 'chunks' from retriever
        relevant_ids: Ground truth relevant chunk IDs (if available)
        reference_text: Ground truth text (if available)
        latency_ms: Query latency in milliseconds
    
    Returns:
        Dict of metric name → value
    """
    chunks = query_result.get("chunks", [])
    retrieved_ids = [c["id"] for c in chunks]
    distances = [c["distance"] for c in chunks if c.get("distance") is not None]
    retrieved_texts = [c["text"] for c in chunks]

    metrics = {
        "num_results": len(chunks),
        "avg_similarity": round(average_similarity(distances), 4),
        "latency_ms": round(latency_ms, 2),
    }

    if relevant_ids:
        for k in [1, 3, 5]:
            metrics[f"recall@{k}"] = round(
                recall_at_k(relevant_ids, retrieved_ids, k), 4
            )
        metrics["mrr"] = round(
            mean_reciprocal_rank(relevant_ids, retrieved_ids), 4
        )

    if reference_text:
        metrics["chunk_coverage"] = round(
            chunk_coverage(retrieved_texts, reference_text), 4
        )

    return metrics
