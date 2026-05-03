"""
ChromaDB vector store operations.
"""
import logging
from typing import List, Dict, Any, Optional

import chromadb

from backend.config import CHROMA_PATH, collection_name

logger = logging.getLogger(__name__)

# Singleton client
_client: Optional[chromadb.ClientAPI] = None


def get_client() -> chromadb.ClientAPI:
    """Get or create the ChromaDB persistent client."""
    global _client
    if _client is None:
        _client = chromadb.PersistentClient(path=CHROMA_PATH)
        logger.info(f"ChromaDB initialized at {CHROMA_PATH}")
    return _client


def get_or_create_collection(
    strategy: str, chunk_size: int = None
) -> chromadb.Collection:
    """Get or create a collection for the given strategy/size combo."""
    client = get_client()
    name = collection_name(strategy, chunk_size)
    return client.get_or_create_collection(
        name=name,
        metadata={"hnsw:space": "cosine"},
    )


def add_chunks(
    chunks: List[Dict[str, Any]],
    embeddings: List[List[float]],
    strategy: str,
    chunk_size: int = None,
    doc_id: str = None,
) -> int:
    """
    Add chunked documents with their embeddings to ChromaDB.
    
    Args:
        chunks: List of chunk dicts (must have 'text', 'index', 'metadata')
        embeddings: Corresponding embedding vectors
        strategy: Chunking strategy name
        chunk_size: Chunk size (for fixed strategy)
        doc_id: Document ID for grouping
    
    Returns:
        Number of chunks added
    """
    coll = get_or_create_collection(strategy, chunk_size)

    ids = []
    documents = []
    metadatas = []

    for i, chunk in enumerate(chunks):
        chunk_id = f"{doc_id}_{strategy}_{i}" if doc_id else f"{strategy}_{i}"
        ids.append(chunk_id)
        documents.append(chunk["text"])

        meta = {
            "strategy": strategy,
            "chunk_index": chunk.get("index", i),
            "doc_id": doc_id or "unknown",
        }

        # Add chunk-specific metadata
        if "char_start" in chunk:
            meta["char_start"] = chunk["char_start"]
            meta["char_end"] = chunk["char_end"]
        if "chunk_size" in chunk:
            meta["chunk_size"] = chunk["chunk_size"]
        if "sentence_count" in chunk:
            meta["sentence_count"] = chunk["sentence_count"]
        if "parent_index" in chunk:
            meta["parent_index"] = chunk["parent_index"]
            meta["child_index"] = chunk["child_index"]

        # Include source filename if available
        chunk_meta = chunk.get("metadata", {})
        if "filename" in chunk_meta:
            meta["filename"] = chunk_meta["filename"]

        metadatas.append(meta)

    coll.add(
        ids=ids,
        documents=documents,
        embeddings=embeddings,
        metadatas=metadatas,
    )

    logger.info(
        f"Added {len(ids)} chunks to collection "
        f"'{collection_name(strategy, chunk_size)}'"
    )
    return len(ids)


def query_collection(
    query_embedding: List[float],
    strategy: str,
    chunk_size: int = None,
    top_k: int = 5,
    where: Optional[Dict] = None,
) -> Dict[str, Any]:
    """
    Query a collection by embedding similarity.
    
    Returns:
        ChromaDB results dict with 'ids', 'documents', 'metadatas', 'distances'
    """
    coll = get_or_create_collection(strategy, chunk_size)

    query_params = {
        "query_embeddings": [query_embedding],
        "n_results": min(top_k, coll.count()) if coll.count() > 0 else 1,
    }
    if where:
        query_params["where"] = where

    try:
        results = coll.query(**query_params)
    except Exception as e:
        logger.error(f"Query error: {e}")
        results = {"ids": [[]], "documents": [[]], "metadatas": [[]], "distances": [[]]}

    return results


def delete_document(doc_id: str) -> int:
    """Delete all chunks associated with a document ID across all collections."""
    client = get_client()
    deleted = 0

    for coll_info in client.list_collections():
        try:
            coll = client.get_collection(coll_info.name)
            # Get all IDs that belong to this doc
            results = coll.get(where={"doc_id": doc_id})
            if results["ids"]:
                coll.delete(ids=results["ids"])
                deleted += len(results["ids"])
        except Exception as e:
            logger.warning(f"Error deleting from {coll_info.name}: {e}")

    return deleted


def list_collections() -> List[Dict[str, Any]]:
    """List all ChromaDB collections with their sizes."""
    client = get_client()
    collections = []
    for coll_info in client.list_collections():
        coll = client.get_collection(coll_info.name)
        collections.append({
            "name": coll_info.name,
            "count": coll.count(),
            "metadata": coll_info.metadata,
        })
    return collections


def get_parent_chunks(
    child_metadatas: List[Dict],
    strategy: str = "hierarchical",
) -> List[str]:
    """
    For hierarchical retrieval: given child chunk metadata,
    retrieve the full parent chunk texts.
    
    Since parent text is stored directly in the child chunks during ingestion,
    we need to query the collection for sibling chunks and reconstruct parent text.
    """
    coll = get_or_create_collection(strategy)
    parent_indices = set()
    doc_ids = set()

    for meta in child_metadatas:
        if "parent_index" in meta:
            parent_indices.add(meta["parent_index"])
        if "doc_id" in meta:
            doc_ids.add(meta["doc_id"])

    parent_texts = []
    for doc_id in doc_ids:
        for parent_idx in parent_indices:
            try:
                results = coll.get(
                    where={
                        "$and": [
                            {"doc_id": doc_id},
                            {"parent_index": parent_idx},
                        ]
                    }
                )
                if results["documents"]:
                    # Combine all child chunks of this parent
                    combined = " ".join(results["documents"])
                    parent_texts.append(combined)
            except Exception:
                pass

    return parent_texts
