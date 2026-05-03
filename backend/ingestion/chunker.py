"""
Chunking strategies for document splitting.

Three strategies:
  1. Fixed-size  — split by character count with overlap
  2. Semantic    — split by sentence similarity breakpoints
  3. Hierarchical — two-level parent/child chunks
"""
import re
import math
from typing import List, Dict, Any, Optional

from backend.config import (
    DEFAULT_CHUNK_SIZE,
    DEFAULT_CHUNK_OVERLAP,
    SEMANTIC_SIMILARITY_THRESHOLD,
    HIERARCHICAL_PARENT_SIZE,
    HIERARCHICAL_CHILD_SIZE,
    HIERARCHICAL_CHILD_OVERLAP,
)


# ---------------------------------------------------------------------------
# Utility: sentence splitting
# ---------------------------------------------------------------------------
_SENTENCE_RE = re.compile(
    r'(?<=[.!?])\s+|(?<=[.!?])\"?\s*\n|\n{2,}'
)


def _split_sentences(text: str) -> List[str]:
    """Split text into sentences using regex heuristics."""
    sentences = _SENTENCE_RE.split(text)
    # Clean up
    sentences = [s.strip() for s in sentences if s.strip()]
    return sentences


def _cosine_similarity(a: List[float], b: List[float]) -> float:
    """Compute cosine similarity between two vectors."""
    dot = sum(x * y for x, y in zip(a, b))
    norm_a = math.sqrt(sum(x * x for x in a))
    norm_b = math.sqrt(sum(x * x for x in b))
    if norm_a == 0 or norm_b == 0:
        return 0.0
    return dot / (norm_a * norm_b)


# ---------------------------------------------------------------------------
# Strategy 1: Fixed-Size Chunking
# ---------------------------------------------------------------------------
def chunk_fixed(
    text: str,
    chunk_size: int = DEFAULT_CHUNK_SIZE,
    overlap: int = DEFAULT_CHUNK_OVERLAP,
    metadata: Optional[Dict[str, Any]] = None,
) -> List[Dict[str, Any]]:
    """
    Split text into fixed-size character chunks with overlap.
    
    Args:
        text: The full document text
        chunk_size: Characters per chunk
        overlap: Number of overlapping characters between consecutive chunks
        metadata: Additional metadata to attach to each chunk
    
    Returns:
        List of chunk dicts with 'text', 'index', 'strategy', 'metadata'
    """
    if not text.strip():
        return []

    meta = metadata or {}
    chunks = []
    start = 0
    idx = 0

    while start < len(text):
        end = start + chunk_size
        chunk_text = text[start:end].strip()

        if chunk_text:
            chunks.append({
                "text": chunk_text,
                "index": idx,
                "char_start": start,
                "char_end": min(end, len(text)),
                "strategy": "fixed",
                "chunk_size": chunk_size,
                "metadata": {**meta, "chunk_index": idx},
            })
            idx += 1

        start += chunk_size - overlap
        if start >= len(text):
            break

    return chunks


# ---------------------------------------------------------------------------
# Strategy 2: Semantic Chunking
# ---------------------------------------------------------------------------
def chunk_semantic(
    text: str,
    embeddings_fn=None,
    similarity_threshold: float = SEMANTIC_SIMILARITY_THRESHOLD,
    metadata: Optional[Dict[str, Any]] = None,
) -> List[Dict[str, Any]]:
    """
    Split text by detecting semantic breakpoints between sentences.
    
    Uses embedding similarity between consecutive sentences to find
    natural topic boundaries. When similarity drops below the threshold,
    a new chunk begins.
    
    Args:
        text: The full document text
        embeddings_fn: Callable that takes a list of strings and returns
                       a list of embedding vectors. If None, falls back
                       to fixed chunking.
        similarity_threshold: Cosine similarity threshold below which
                              a new chunk starts (0.0–1.0)
        metadata: Additional metadata to attach to each chunk
    
    Returns:
        List of chunk dicts
    """
    if not text.strip():
        return []

    meta = metadata or {}
    sentences = _split_sentences(text)

    if len(sentences) <= 1:
        return [{
            "text": text.strip(),
            "index": 0,
            "strategy": "semantic",
            "metadata": {**meta, "chunk_index": 0},
        }]

    # If no embedding function provided, fall back to fixed
    if embeddings_fn is None:
        return chunk_fixed(text, metadata=metadata)

    # Embed all sentences
    sentence_embeddings = embeddings_fn(sentences)

    # Find breakpoints where similarity drops
    chunks = []
    current_sentences = [sentences[0]]
    idx = 0

    for i in range(1, len(sentences)):
        sim = _cosine_similarity(
            sentence_embeddings[i - 1], sentence_embeddings[i]
        )

        if sim < similarity_threshold:
            # Breakpoint — save current chunk, start new one
            chunk_text = " ".join(current_sentences).strip()
            if chunk_text:
                chunks.append({
                    "text": chunk_text,
                    "index": idx,
                    "strategy": "semantic",
                    "sentence_count": len(current_sentences),
                    "metadata": {**meta, "chunk_index": idx},
                })
                idx += 1
            current_sentences = [sentences[i]]
        else:
            current_sentences.append(sentences[i])

    # Don't forget the last chunk
    if current_sentences:
        chunk_text = " ".join(current_sentences).strip()
        if chunk_text:
            chunks.append({
                "text": chunk_text,
                "index": idx,
                "strategy": "semantic",
                "sentence_count": len(current_sentences),
                "metadata": {**meta, "chunk_index": idx},
            })

    return chunks


# ---------------------------------------------------------------------------
# Strategy 3: Hierarchical Chunking
# ---------------------------------------------------------------------------
def chunk_hierarchical(
    text: str,
    parent_size: int = HIERARCHICAL_PARENT_SIZE,
    child_size: int = HIERARCHICAL_CHILD_SIZE,
    child_overlap: int = HIERARCHICAL_CHILD_OVERLAP,
    metadata: Optional[Dict[str, Any]] = None,
) -> List[Dict[str, Any]]:
    """
    Two-level chunking: large parent chunks containing smaller child chunks.
    
    Retrieval is done on child chunks (more precise matching), but the
    parent chunk is passed to the LLM (more context).
    
    Args:
        text: The full document text
        parent_size: Characters per parent chunk
        child_size: Characters per child chunk
        child_overlap: Overlap between consecutive child chunks
        metadata: Additional metadata
    
    Returns:
        List of child chunk dicts, each containing a 'parent_text' field
    """
    if not text.strip():
        return []

    meta = metadata or {}
    all_children = []
    parent_idx = 0
    child_global_idx = 0

    # First, split into parent chunks (no overlap for parents)
    parent_start = 0
    while parent_start < len(text):
        parent_end = parent_start + parent_size
        parent_text = text[parent_start:parent_end].strip()

        if parent_text:
            # Split this parent into child chunks
            child_start = 0
            child_local_idx = 0

            while child_start < len(parent_text):
                child_end = child_start + child_size
                child_text = parent_text[child_start:child_end].strip()

                if child_text:
                    all_children.append({
                        "text": child_text,
                        "index": child_global_idx,
                        "strategy": "hierarchical",
                        "parent_text": parent_text,
                        "parent_index": parent_idx,
                        "child_index": child_local_idx,
                        "metadata": {
                            **meta,
                            "chunk_index": child_global_idx,
                            "parent_index": parent_idx,
                            "child_index": child_local_idx,
                        },
                    })
                    child_global_idx += 1
                    child_local_idx += 1

                child_start += child_size - child_overlap
                if child_start >= len(parent_text):
                    break

            parent_idx += 1

        parent_start += parent_size

    return all_children


# ---------------------------------------------------------------------------
# Public dispatcher
# ---------------------------------------------------------------------------
def chunk_document(
    text: str,
    strategy: str = "fixed",
    chunk_size: int = DEFAULT_CHUNK_SIZE,
    overlap: int = DEFAULT_CHUNK_OVERLAP,
    embeddings_fn=None,
    metadata: Optional[Dict[str, Any]] = None,
) -> List[Dict[str, Any]]:
    """
    Chunk a document using the specified strategy.
    
    Args:
        text: Document text
        strategy: One of 'fixed', 'semantic', 'hierarchical', 'code'
        chunk_size: Size param (used by fixed; ignored by others)
        overlap: Overlap param (used by fixed)
        embeddings_fn: Embedding function for semantic chunking
        metadata: Extra metadata for each chunk
    
    Returns:
        List of chunk dicts
    """
    if strategy == "fixed":
        return chunk_fixed(text, chunk_size=chunk_size, overlap=overlap, metadata=metadata)
    elif strategy == "semantic":
        return chunk_semantic(text, embeddings_fn=embeddings_fn, metadata=metadata)
    elif strategy == "hierarchical":
        return chunk_hierarchical(text, metadata=metadata)
    elif strategy == "code":
        return chunk_code(text, metadata=metadata)
    else:
        raise ValueError(
            f"Unknown chunking strategy: {strategy}. "
            "Choose from: fixed, semantic, hierarchical, code"
        )


# ---------------------------------------------------------------------------
# Strategy 4: Code-Aware Chunking
# ---------------------------------------------------------------------------

# Regex patterns that signal a top-level code boundary
_CODE_BOUNDARY_RE = re.compile(
    r'^(?:'
    r'(?:async\s+)?def\s+\w+'          # Python: def / async def
    r'|class\s+\w+'                     # Python/Java/JS: class
    r'|(?:export\s+)?(?:default\s+)?'
      r'(?:async\s+)?function\s+\w+'   # JS/TS: function
    r'|(?:export\s+)?(?:const|let|var)\s+\w+\s*=\s*(?:async\s+)?\('  # JS arrow fn
    r'|(?:public|private|protected|static|async)[\s\w]*\s+\w+\s*\('  # Java/C#
    r'|fn\s+\w+'                        # Rust
    r'|func\s+\w+'                      # Go / Swift
    r'|impl\s+\w+'                      # Rust impl block
    r'|sub\s+\w+'                       # Perl/VB
    r')',
    re.MULTILINE
)

_MIN_CODE_CHUNK = 100   # chars — ignore tiny fragments
_MAX_CODE_CHUNK = 2000  # chars — split very large functions


def chunk_code(
    text: str,
    metadata: Optional[Dict[str, Any]] = None,
) -> List[Dict[str, Any]]:
    """
    Code-aware chunking: splits source code on function/class boundaries.

    Algorithm:
      1. Find all boundary lines (def, class, function, fn, etc.)
      2. Each boundary → start of a new chunk
      3. Very large chunks are further split at MAX_CODE_CHUNK
      4. Tiny fragments are merged into the previous chunk

    Returns chunks with 'language' and 'kind' (function/class/other) metadata.
    """
    if not text.strip():
        return []

    meta = metadata or {}
    lines = text.splitlines(keepends=True)
    boundary_indices = [0]  # always start a chunk at line 0

    for i, line in enumerate(lines):
        if i == 0:
            continue
        if _CODE_BOUNDARY_RE.match(line):
            boundary_indices.append(i)

    # Build raw segments from boundaries
    raw_segments: List[str] = []
    for k, start in enumerate(boundary_indices):
        end = boundary_indices[k + 1] if k + 1 < len(boundary_indices) else len(lines)
        segment = "".join(lines[start:end])
        raw_segments.append(segment)

    # Post-process: split oversized, merge undersized
    processed: List[str] = []
    for seg in raw_segments:
        if len(seg) > _MAX_CODE_CHUNK:
            # Hard-split on blank lines within the segment
            sub = re.split(r'\n{2,}', seg)
            buf = ""
            for part in sub:
                if len(buf) + len(part) > _MAX_CODE_CHUNK and buf:
                    processed.append(buf)
                    buf = part
                else:
                    buf = buf + "\n\n" + part if buf else part
            if buf:
                processed.append(buf)
        elif len(seg.strip()) < _MIN_CODE_CHUNK and processed:
            # Merge tiny fragments into previous chunk
            processed[-1] += "\n" + seg
        else:
            processed.append(seg)

    # Build final chunk dicts
    chunks = []
    for idx, seg_text in enumerate(processed):
        seg_text = seg_text.strip()
        if not seg_text:
            continue

        # Detect kind from first non-empty line
        first_line = seg_text.lstrip().split("\n")[0]
        if re.match(r'class\s+', first_line):
            kind = "class"
        elif re.match(r'(?:async\s+)?(?:def|function|fn|func)\s+', first_line):
            kind = "function"
        else:
            kind = "other"

        chunks.append({
            "text": seg_text,
            "index": idx,
            "strategy": "code",
            "kind": kind,
            "metadata": {
                **meta,
                "chunk_index": idx,
                "kind": kind,
                "language": meta.get("language", "unknown"),
            },
        })

    return chunks if chunks else chunk_fixed(text, metadata=metadata)

