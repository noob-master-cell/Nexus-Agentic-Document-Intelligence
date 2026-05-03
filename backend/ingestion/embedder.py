"""
Embedding wrapper — supports nomic-embed-text and mxbai-embed-large via Ollama.
"""
import logging
from typing import List, AsyncGenerator, Dict, Any
import asyncio

import ollama as ollama_client

from backend.config import EMBEDDING_MODEL

logger = logging.getLogger(__name__)


def _get_query_prefix() -> str:
    """Return the correct query prefix for the active embedding model."""
    if "mxbai" in EMBEDDING_MODEL:
        # mxbai-embed-large uses this prefix for retrieval queries
        return "Represent this sentence for searching relevant passages: "
    elif "nomic" in EMBEDDING_MODEL:
        return "search_query: "
    return ""  # Most other models need no prefix


def embed_text(text: str) -> List[float]:
    """
    Embed a single text string via Ollama.
    No prefix added here — use embed_query() for retrieval queries.
    """
    # Truncate text to ~500 tokens (2000 chars) to prevent Ollama context length errors
    safe_text = text[:2000]
    try:
        response = ollama_client.embeddings(model=EMBEDDING_MODEL, prompt=safe_text, options={"truncate": True})
    except TypeError:
        # Fallback if Ollama client is old and doesn't support options in embeddings
        response = ollama_client.embeddings(model=EMBEDDING_MODEL, prompt=safe_text)
    return response["embedding"]


def embed_query(question: str) -> List[float]:
    """
    Embed a search query with the correct model-specific prefix.
    Use this for retrieval, not for indexing documents.
    """
    prefix = _get_query_prefix()
    safe_question = question[:2000]
    try:
        response = ollama_client.embeddings(model=EMBEDDING_MODEL, prompt=f"{prefix}{safe_question}", options={"truncate": True})
    except TypeError:
        response = ollama_client.embeddings(model=EMBEDDING_MODEL, prompt=f"{prefix}{safe_question}")
    return response["embedding"]


def embed_batch(texts: List[str], show_progress: bool = False) -> List[List[float]]:
    """
    Embed a batch of texts. Processes sequentially through Ollama.
    
    Args:
        texts: List of text strings to embed
        show_progress: If True, log progress every 10 items
    
    Returns:
        List of embedding vectors (same order as input)
    """
    embeddings = []
    total = len(texts)

    for i, text in enumerate(texts):
        emb = embed_text(text)
        embeddings.append(emb)

        if show_progress and (i + 1) % 10 == 0:
            logger.info(f"  Embedded {i + 1}/{total} chunks")

    if show_progress:
        logger.info(f"  Embedded {total}/{total} chunks — done")

    return embeddings


def embed_for_semantic_chunking(sentences: List[str]) -> List[List[float]]:
    """
    Embed sentences for semantic chunking.
    Thin wrapper around embed_batch for clarity.
    """
    return embed_batch(sentences)


async def embed_batch_async(texts: List[str]) -> AsyncGenerator[Dict[str, Any], None]:
    """
    Asynchronously embed a batch of texts and yield progress.
    Used for SSE streaming during document upload.
    
    Yields:
        Dict containing 'embedding', 'current', and 'total'
    """
    total = len(texts)
    
    for i, text in enumerate(texts):
        # Run the synchronous ollama client in a thread pool to avoid blocking the event loop
        emb = await asyncio.to_thread(embed_text, text)
        yield {
            "embedding": emb,
            "current": i + 1,
            "total": total
        }
