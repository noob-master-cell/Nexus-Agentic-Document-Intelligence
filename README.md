# Nexus — Agentic Document Intelligence

> **Your documents never leave your machine.** A privacy-first RAG system where embedding, retrieval, generation, and evaluation all run locally.

## Why Local RAG?

| Cloud RAG | Nexus (Local) |
|-----------|---------------|
| Data sent to third-party APIs | Everything runs on your machine |
| Monthly API costs | Free after model download |
| Vendor lock-in | Fully open-source stack |
| Compliance headaches | GDPR/HIPAA friendly by design |
| Internet required | Works completely offline |

## Features

### Retrieval Pipeline
- **Hybrid Search** — Dense vector retrieval + BM25 sparse matching fused via Reciprocal Rank Fusion (RRF)
- **HyDE** — Hypothetical Document Embeddings to bridge query-document vocabulary gap
- **MMR Re-ranking** — Maximal Marginal Relevance for diversity-aware result selection
- **Query Rewriting** — Context-aware conversational search for multi-turn dialogues
- **Agentic Routing** — LLM-based router that dynamically selects between document search, web search, or direct answer

### Chunking Strategies
- **Fixed-Size** — Equal-size character chunks with configurable overlap
- **Semantic** — Embedding similarity breakpoints for topic-coherent splits
- **Hierarchical** — Parent/child chunks: retrieve precisely, generate with rich context
- **Code-Aware** — Splits by function/class boundaries with language detection

### Evaluation & Observability
- **Faithfulness Check** — Post-generation hallucination detection that scores answer groundedness against source chunks
- **Relevancy Scoring** — Evaluates whether the answer addresses the question asked
- **Benchmarking Suite** — Compare retrieval quality across strategies with similarity, coverage, and latency metrics
- **Confidence Scoring** — Real-time source similarity aggregation displayed per response

### UX
- **SSE Streaming** — Token-by-token real-time response rendering
- **Chat History** — Persistent sessions with SQLite, rename/delete support
- **Chat Export** — One-click download conversations as Markdown
- **Drag & Drop Upload** — PDF, text, code files, and URL ingestion
- **Document Filtering** — Query specific documents or your entire knowledge base
- **Web Search Fallback** — DuckDuckGo + Wikipedia when documents don't have the answer

## Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                         Frontend (React)                        │
│  Chat UI · Document Upload · Benchmarking · Session Management  │
└──────────────────────────┬──────────────────────────────────────┘
                           │ SSE / REST
┌──────────────────────────▼──────────────────────────────────────┐
│                      FastAPI Backend                            │
│                                                                 │
│  ┌──────────┐  ┌──────────┐  ┌───────────┐  ┌──────────────┐  │
│  │  Agentic  │  │  Query   │  │   HyDE    │  │  Faithfulness │  │
│  │  Router   │→ │ Rewriter │→ │ Expansion │→ │  Evaluator   │  │
│  └──────────┘  └──────────┘  └───────────┘  └──────────────┘  │
│                                                                 │
│  ┌──────────────────────────────────────────────────────────┐  │
│  │              7-Stage Retrieval Pipeline                   │  │
│  │  Embed → Vector Search → BM25 → RRF Fusion → MMR → LLM  │  │
│  └──────────────────────────────────────────────────────────┘  │
│                                                                 │
│  ┌──────────┐  ┌──────────┐  ┌──────────┐  ┌──────────────┐  │
│  │  Loader  │  │  Chunker │  │ Embedder │  │  Web Search  │  │
│  │ PDF/TXT/ │  │ 4 strats │  │ nomic /  │  │  DDG + Wiki  │  │
│  │ Code/URL │  │          │  │ mxbai    │  │              │  │
│  └──────────┘  └──────────┘  └──────────┘  └──────────────┘  │
└────────┬───────────────┬────────────────────┬──────────────────┘
         │               │                    │
    ┌────▼────┐    ┌─────▼─────┐       ┌──────▼──────┐
    │ SQLite  │    │ ChromaDB  │       │   Ollama    │
    │ Sessions│    │  Vectors  │       │ LLM + Embed │
    └─────────┘    └───────────┘       └─────────────┘
```

## Tech Stack

| Layer | Technology |
|-------|-----------|
| **LLM** | Qwen 3.5 9B via Ollama |
| **Embeddings** | nomic-embed-text (768-dim) via Ollama |
| **Vector DB** | ChromaDB (persistent, local) |
| **Backend** | FastAPI + SSE streaming |
| **Frontend** | React + Vite + Framer Motion |
| **Chat Storage** | SQLite |
| **Web Search** | DuckDuckGo Lite + Wikipedia API |

## Quick Start

### Prerequisites

1. Install [Ollama](https://ollama.com/download)
2. Pull the required models:
```bash
ollama pull nomic-embed-text
ollama pull qwen3.5:9b
```

### Run

```bash
# Clone and enter the project
git clone <your-repo-url>
cd nexus

# Backend
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
uvicorn backend.main:app --host 0.0.0.0 --port 8000 --reload

# Frontend (new terminal)
cd frontend
npm install
npm run dev
```

Open **http://localhost:5174**

### One-Command Start
```bash
chmod +x run.sh
./run.sh
```

## API Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| `GET` | `/api/health` | System health + Ollama status |
| `POST` | `/api/upload` | Upload & index a document (SSE progress) |
| `POST` | `/api/upload-url` | Ingest a URL |
| `POST` | `/api/upload-multi-strategy` | Index with all strategies |
| `GET` | `/api/documents` | List uploaded documents |
| `DELETE` | `/api/documents/{filename}` | Delete document + vectors |
| `POST` | `/api/query` | Ask a question (SSE streaming + eval) |
| `POST` | `/api/query/sync` | Non-streaming query |
| `GET` | `/api/benchmark` | Run retrieval benchmark |
| `GET` | `/api/collections` | List ChromaDB collections |
| `GET` | `/api/chat/sessions` | List chat sessions |
| `GET` | `/api/chat/sessions/{id}/export` | Export chat as Markdown |

## Retrieval Pipeline Deep Dive

```
User Query
    │
    ▼
┌─────────────────┐
│  Agentic Router  │ → Classifies: vector_db / web_search / direct_answer
└────────┬────────┘
         ▼
┌─────────────────┐
│  Query Rewriter  │ → Resolves pronouns using chat history
└────────┬────────┘
         ▼
┌─────────────────┐
│  HyDE Expansion  │ → Generates hypothetical answer to improve embedding match
└────────┬────────┘
         ▼
┌─────────────────┐
│  Vector Search   │ → Fetches 4x top_k candidates from ChromaDB (cosine)
└────────┬────────┘
         ▼
┌─────────────────┐
│  BM25 Scoring    │ → Lexical relevance on retrieved set
└────────┬────────┘
         ▼
┌─────────────────┐
│  RRF Fusion      │ → Reciprocal Rank Fusion combines vector + BM25 rankings
└────────┬────────┘
         ▼
┌─────────────────┐
│  MMR Re-ranking  │ → Balances relevance vs diversity (λ=0.6)
└────────┬────────┘
         ▼
┌─────────────────┐
│  LLM Generation  │ → Streams answer with source citations
└────────┬────────┘
         ▼
┌─────────────────┐
│  Faithfulness    │ → Checks each claim against source context
│  Evaluation      │ → Scores groundedness + relevancy
└─────────────────┘
```

## Project Structure

```
├── backend/
│   ├── main.py                 # FastAPI entry point
│   ├── config.py               # Centralized settings
│   ├── database/               # SQLite session management
│   ├── ingestion/
│   │   ├── loader.py           # PDF, text, code, URL extraction
│   │   ├── chunker.py          # 4 chunking strategies
│   │   └── embedder.py         # Ollama embedding wrapper
│   ├── retrieval/
│   │   ├── retriever.py        # Hybrid search + RRF + MMR
│   │   ├── vector_store.py     # ChromaDB operations
│   │   └── web_search.py       # DuckDuckGo + Wikipedia fallback
│   ├── generation/
│   │   ├── llm.py              # Ollama streaming + HyDE + rewriting
│   │   ├── prompts.py          # RAG prompt templates
│   │   ├── router.py           # Agentic query classification
│   │   └── evaluator.py        # Faithfulness + relevancy checks
│   ├── benchmark/
│   │   ├── runner.py           # Cross-strategy evaluation
│   │   ├── metrics.py          # Similarity, coverage, latency
│   │   └── golden_dataset.py   # Test queries
│   └── api/
│       ├── routes.py           # All API endpoints
│       └── schemas.py          # Pydantic models
├── frontend/
│   └── src/
│       ├── App.jsx             # Main app layout
│       ├── components/
│       │   ├── ChatArea.jsx    # Chat + streaming + evaluation UI
│       │   └── Sidebar.jsx     # Upload + sessions + settings
│       └── index.css           # Design system
├── requirements.txt
├── run.sh                      # One-command startup
└── .env                        # Configuration
```

## Configuration

All settings via `.env`:

```env
LLM_MODEL=qwen3.5:9b
EMBEDDING_MODEL=nomic-embed-text
OLLAMA_HOST=http://localhost:11434
TOP_K=5
DEFAULT_CHUNK_SIZE=500
```

## License

MIT
