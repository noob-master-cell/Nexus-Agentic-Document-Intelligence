"""
Pydantic models for API request/response validation.
"""
from typing import List, Dict, Any, Optional
from pydantic import BaseModel, Field


# --- Requests ---

class QueryRequest(BaseModel):
    """Request body for asking a question."""
    question: str = Field(..., min_length=1, description="The question to ask")
    strategy: str = Field(
        default="fixed",
        description="Chunking strategy: fixed, semantic, or hierarchical",
    )
    chunk_size: int = Field(
        default=500,
        description="Chunk size for fixed strategy",
    )
    top_k: int = Field(
        default=5, ge=1, le=20,
        description="Number of chunks to retrieve",
    )
    model: Optional[str] = Field(
        default=None,
        description="Optional model override"
    )
    history: Optional[List[Dict[str, str]]] = Field(
        default=None,
        description="List of previous chat messages: [{'role': 'user', 'text': '...'}, ...]",
    )
    session_id: Optional[str] = Field(
        default=None,
        description="ID of the chat session to persist messages to",
    )
    document_filters: Optional[List[str]] = Field(
        default=None,
        description="List of filenames to restrict the query to",
    )


class IngestRequest(BaseModel):
    """Request body for document ingestion settings."""
    strategy: str = Field(
        default="fixed",
        description="Chunking strategy to use",
    )
    chunk_size: int = Field(
        default=500,
        description="Chunk size for fixed strategy",
    )
    chunk_overlap: int = Field(
        default=50,
        description="Overlap between chunks (fixed strategy)",
    )


# --- Responses ---

class DocumentInfo(BaseModel):
    """Information about an uploaded document."""
    id: str
    filename: str
    file_type: str
    char_count: int
    chunk_count: Optional[int] = None
    strategies_indexed: Optional[List[str]] = None


class ChunkResult(BaseModel):
    """A single retrieved chunk."""
    id: str
    text: str
    similarity: Optional[float] = None
    metadata: Dict[str, Any] = {}


class QueryResponse(BaseModel):
    """Non-streaming query response."""
    answer: str
    chunks: List[ChunkResult]
    sources: List[Dict[str, Any]]
    strategy: str
    latency_ms: float


class BenchmarkStrategyResult(BaseModel):
    """Benchmark results for a single strategy."""
    label: str
    strategy: str
    chunk_size: Optional[int] = None
    queries_run: int
    aggregate_metrics: Dict[str, float]
    query_results: List[Dict[str, Any]]


class BenchmarkResponse(BaseModel):
    """Full benchmark results."""
    total_queries: int
    top_k: int
    strategy_results: List[BenchmarkStrategyResult]
    error: Optional[str] = None


class HealthResponse(BaseModel):
    """Health check response."""
    status: str
    ollama_connected: bool
    models_available: List[str]
    collections: List[Dict[str, Any]]
    documents_count: int
