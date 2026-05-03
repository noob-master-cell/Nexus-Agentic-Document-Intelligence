"""
Centralized configuration for the Local RAG system.
All settings are loaded from environment variables with sensible defaults.
"""
import os
from pathlib import Path
from dotenv import load_dotenv

# Load .env file
load_dotenv()

# --- Paths ---
BASE_DIR = Path(__file__).resolve().parent.parent
CHROMA_PATH = os.getenv("CHROMA_PATH", str(BASE_DIR / "chroma_db"))
UPLOAD_DIR = str(BASE_DIR / "uploads")

# --- Ollama / Cloud LLM ---
OLLAMA_HOST = os.getenv("OLLAMA_HOST", "http://localhost:11434")
EMBEDDING_MODEL = os.getenv("EMBEDDING_MODEL", "mxbai-embed-large")
LLM_MODEL = os.getenv("LLM_MODEL", "qwen3.5:9b")

# Cloud provider support (OpenAI compatible)
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")
OPENAI_API_BASE = os.getenv("OPENAI_API_BASE", "https://api.openai.com/v1")

# --- Chunking defaults ---
DEFAULT_CHUNK_SIZE = int(os.getenv("DEFAULT_CHUNK_SIZE", "500"))
DEFAULT_CHUNK_OVERLAP = int(os.getenv("DEFAULT_CHUNK_OVERLAP", "100"))

# Semantic chunking
SEMANTIC_SIMILARITY_THRESHOLD = float(
    os.getenv("SEMANTIC_SIMILARITY_THRESHOLD", "0.5")
)

# Hierarchical chunking
HIERARCHICAL_PARENT_SIZE = int(os.getenv("HIERARCHICAL_PARENT_SIZE", "1500"))
HIERARCHICAL_CHILD_SIZE = int(os.getenv("HIERARCHICAL_CHILD_SIZE", "300"))
HIERARCHICAL_CHILD_OVERLAP = int(os.getenv("HIERARCHICAL_CHILD_OVERLAP", "30"))

# --- Retrieval ---
TOP_K = int(os.getenv("TOP_K", "8"))

# --- Embedding dimension ---
# mxbai-embed-large = 1024, nomic-embed-text = 768
EMBEDDING_DIM = 1024 if "mxbai" in EMBEDDING_MODEL else 768

# --- Collection naming ---
def collection_name(strategy: str, chunk_size: int = None) -> str:
    """Generate a ChromaDB collection name from strategy + size."""
    if strategy == "fixed" and chunk_size:
        return f"docs_fixed_{chunk_size}"
    elif strategy == "semantic":
        return "docs_semantic"
    elif strategy == "hierarchical":
        return "docs_hierarchical"
    else:
        return f"docs_{strategy}"
