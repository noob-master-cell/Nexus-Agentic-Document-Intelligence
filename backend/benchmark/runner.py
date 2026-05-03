"""
Benchmark runner — orchestrates retrieval quality evaluation across
different chunking strategies and chunk sizes.
"""
import logging
from typing import List, Dict, Any

from backend.benchmark.golden_dataset import get_golden_dataset
from backend.benchmark.metrics import (
    Timer,
    average_similarity,
    chunk_coverage,
)
from backend.ingestion.embedder import embed_text
from backend.retrieval.vector_store import query_collection, list_collections
from backend.generation.llm import generate_hyde_document
from backend.config import TOP_K

logger = logging.getLogger(__name__)


async def run_benchmark(
    strategies: List[str] = None,
    chunk_sizes: List[int] = None,
    top_k: int = TOP_K,
) -> Dict[str, Any]:
    """
    Run a full benchmark across strategies and chunk sizes.
    
    For each strategy/size combination that has a populated collection:
    1. Run all golden dataset queries
    2. Compute retrieval metrics
    3. Aggregate results
    
    Args:
        strategies: List of strategies to benchmark (default: all)
        chunk_sizes: List of chunk sizes for fixed strategy (default: [200, 500, 1000])
        top_k: Number of results to retrieve per query
    
    Returns:
        Structured benchmark results dict
    """
    if strategies is None:
        strategies = ["fixed", "semantic", "hierarchical"]
    if chunk_sizes is None:
        chunk_sizes = [200, 500, 1000]

    golden = get_golden_dataset()
    available_collections = {c["name"] for c in list_collections()}

    results = {
        "total_queries": len(golden),
        "top_k": top_k,
        "strategy_results": [],
    }

    # Build the configurations to test
    configs = []
    for strategy in strategies:
        if strategy == "fixed":
            for size in chunk_sizes:
                coll_name = f"docs_fixed_{size}"
                if coll_name in available_collections:
                    configs.append({
                        "strategy": strategy,
                        "chunk_size": size,
                        "label": f"Fixed ({size} chars)",
                    })
        else:
            coll_name = f"docs_{strategy}"
            if coll_name in available_collections:
                configs.append({
                    "strategy": strategy,
                    "chunk_size": None,
                    "label": strategy.capitalize(),
                })

    if not configs:
        return {
            **results,
            "error": "No populated collections found. Upload and process documents first.",
        }

    # Run queries for each configuration
    for config in configs:
        logger.info(f"Benchmarking: {config['label']}")
        config_results = await _benchmark_config(
            config, golden, top_k
        )
        results["strategy_results"].append(config_results)

    return results


async def _benchmark_config(
    config: Dict[str, Any],
    golden: List[Dict[str, Any]],
    top_k: int,
) -> Dict[str, Any]:
    """Run benchmark for a single configuration."""
    strategy = config["strategy"]
    chunk_size = config["chunk_size"]
    label = config["label"]

    query_results = []
    total_latency = 0
    total_similarity = 0
    total_coverage = 0
    valid_queries = 0

    for q in golden:
        try:
            # 1. HyDE: Generate hypothetical answer to boost semantic similarity
            expanded_query = await generate_hyde_document(q["question"])
            
            with Timer() as t:
                # 2. Embed the expanded hypothetical answer, not the short question
                query_embedding = embed_text(expanded_query)
                # 3. Retrieve
                results = query_collection(
                    query_embedding=query_embedding,
                    strategy=strategy,
                    chunk_size=chunk_size,
                    top_k=top_k,
                )

            distances = (
                results["distances"][0]
                if results["distances"] and results["distances"][0]
                else []
            )
            retrieved_texts = (
                results["documents"][0]
                if results["documents"] and results["documents"][0]
                else []
            )

            avg_sim = average_similarity(distances)
            coverage = chunk_coverage(retrieved_texts, q["reference_text"])

            query_result = {
                "question_id": q["id"],
                "question": q["question"],
                "difficulty": q["difficulty"],
                "num_results": len(retrieved_texts),
                "avg_similarity": round(avg_sim, 4),
                "chunk_coverage": round(coverage, 4),
                "latency_ms": round(t.elapsed_ms, 2),
            }

            query_results.append(query_result)
            total_latency += t.elapsed_ms
            total_similarity += avg_sim
            total_coverage += coverage
            valid_queries += 1

        except Exception as e:
            logger.warning(f"Query {q['id']} failed: {e}")
            query_results.append({
                "question_id": q["id"],
                "question": q["question"],
                "error": str(e),
            })

    # Aggregate metrics
    avg_metrics = {}
    if valid_queries > 0:
        avg_metrics = {
            "avg_similarity": round(total_similarity / valid_queries, 4),
            "avg_coverage": round(total_coverage / valid_queries, 4),
            "avg_latency_ms": round(total_latency / valid_queries, 2),
            "total_latency_ms": round(total_latency, 2),
        }

    return {
        "label": label,
        "strategy": strategy,
        "chunk_size": chunk_size,
        "queries_run": valid_queries,
        "queries_total": len(golden),
        "aggregate_metrics": avg_metrics,
        "query_results": query_results,
    }
