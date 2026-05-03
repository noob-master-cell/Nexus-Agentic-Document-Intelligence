"""
FastAPI routes — all API endpoints for the Local RAG system.
"""
import os
import json
import logging
import asyncio
import uuid
from typing import List

import httpx
from fastapi import APIRouter, UploadFile, File, HTTPException, Query, Depends
from sse_starlette.sse import EventSourceResponse
import sqlite3
import datetime

from backend.database.db import get_session, get_db_connection as _db_ctx

from backend.config import (
    OLLAMA_HOST,
    UPLOAD_DIR,
    DEFAULT_CHUNK_SIZE,
    DEFAULT_CHUNK_OVERLAP,
    TOP_K,
)
from backend.ingestion.loader import (
    load_file,
    load_url,
    save_upload,
    list_uploaded_files,
    TEXT_EXTENSIONS,
    CODE_EXTENSIONS
)
from backend.ingestion.chunker import chunk_document
from backend.ingestion.embedder import embed_batch, embed_for_semantic_chunking, embed_batch_async
from backend.retrieval.vector_store import (
    add_chunks,
    list_collections,
    delete_document,
)
from backend.retrieval.retriever import retrieve, format_context, get_source_citations
from backend.retrieval.web_search import perform_web_search
from backend.generation.llm import stream_generate, rewrite_query, generate_hyde_document
from backend.generation.router import route_query
from backend.generation.evaluator import check_faithfulness, check_relevancy
from backend.benchmark.runner import run_benchmark
from backend.api.schemas import QueryRequest

logger = logging.getLogger(__name__)
router = APIRouter()


# --------------------------------------------------------------------------
# Health
# --------------------------------------------------------------------------
@router.get("/health")
async def health_check():
    """System health check — Ollama status, models, collections."""
    ollama_ok = False
    models = []

    try:
        async with httpx.AsyncClient(timeout=5.0) as client:
            resp = await client.get(f"{OLLAMA_HOST}/api/tags")
            resp.raise_for_status()
            models = [m["name"] for m in resp.json().get("models", [])]
            ollama_ok = True
    except Exception:
        pass

    collections = list_collections()
    uploads = list_uploaded_files()

    return {
        "status": "healthy" if ollama_ok else "degraded",
        "ollama_connected": ollama_ok,
        "models_available": models,
        "collections": collections,
        "documents_count": len(uploads),
    }


# --------------------------------------------------------------------------
# Document Upload & Management
# --------------------------------------------------------------------------
@router.post("/upload")
async def upload_document(
    file: UploadFile = File(...),
    strategy: str = Query(default="fixed"),
    chunk_size: int = Query(default=DEFAULT_CHUNK_SIZE),
    chunk_overlap: int = Query(default=DEFAULT_CHUNK_OVERLAP),
):
    """
    Upload a document, chunk it, embed it, and store in ChromaDB.
    
    Supports: .pdf, .txt, .md
    """
    # Validate file type
    ext = os.path.splitext(file.filename)[1].lower()
    valid_exts = {".pdf"} | TEXT_EXTENSIONS | set(CODE_EXTENSIONS.keys())
    if ext not in valid_exts:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported file type: {ext}",
        )

    # Read file before generator to prevent FastAPI from closing it prematurely
    file_bytes = await file.read()

    async def upload_generator():
        try:
            # Send initial state
            yield {
                "event": "progress",
                "data": json.dumps({"phase": "saving", "message": "Saving file..."})
            }
            
            # 1. Save uploaded file
            filepath = await asyncio.to_thread(save_upload, file.filename, file_bytes)

            yield {
                "event": "progress",
                "data": json.dumps({"phase": "loading", "message": "Extracting text..."})
            }
            
            # 2. Load and extract text
            doc = await asyncio.to_thread(load_file, filepath)
            
            yield {
                "event": "progress",
                "data": json.dumps({"phase": "chunking", "message": f"Chunking document (strategy: {strategy})..."})
            }

            # 3. Chunk the document
            metadata = {"filename": doc["filename"], "doc_id": doc["id"]}

            if strategy == "semantic":
                chunks = await asyncio.to_thread(
                    chunk_document,
                    doc["content"],
                    strategy="semantic",
                    embeddings_fn=embed_for_semantic_chunking,
                    metadata=metadata,
                )
            else:
                chunks = await asyncio.to_thread(
                    chunk_document,
                    doc["content"],
                    strategy=strategy,
                    chunk_size=chunk_size,
                    overlap=chunk_overlap,
                    metadata=metadata,
                )

            # 4. Embed all chunks with progress streaming
            chunk_texts = [c["text"] for c in chunks]
            embeddings = []
            
            async for progress in embed_batch_async(chunk_texts):
                embeddings.append(progress["embedding"])
                yield {
                    "event": "progress",
                    "data": json.dumps({
                        "phase": "embedding",
                        "current": progress["current"],
                        "total": progress["total"],
                        "message": f"Embedding chunks: {progress['current']} / {progress['total']}"
                    })
                }

            yield {
                "event": "progress",
                "data": json.dumps({"phase": "storing", "message": "Saving vectors to database..."})
            }

            # 5. Store in ChromaDB
            added = await asyncio.to_thread(
                add_chunks,
                chunks=chunks,
                embeddings=embeddings,
                strategy=strategy,
                chunk_size=chunk_size if strategy == "fixed" else None,
                doc_id=doc["id"],
            )

            # Done!
            yield {
                "event": "done",
                "data": json.dumps({
                    "success": True,
                    "document": {
                        "id": doc["id"],
                        "filename": doc["filename"],
                        "file_type": doc["file_type"],
                        "char_count": doc["char_count"],
                        "chunk_count": added,
                        "strategy": strategy,
                        "chunk_size": chunk_size if strategy == "fixed" else None,
                    }
                })
            }

        except Exception as e:
            logger.error(f"Upload error: {e}")
            yield {
                "event": "error",
                "data": json.dumps({"error": str(e)})
            }

    return EventSourceResponse(upload_generator())


from pydantic import BaseModel
class UrlUploadRequest(BaseModel):
    url: str
    strategy: str = "fixed"
    chunk_size: int = DEFAULT_CHUNK_SIZE
    chunk_overlap: int = DEFAULT_CHUNK_OVERLAP

@router.post("/upload-url")
async def upload_url_endpoint(req: UrlUploadRequest):
    """Fetch a URL, extract text, chunk, and embed."""
    if not req.url.startswith("http"):
        raise HTTPException(status_code=400, detail="Invalid URL format. Must start with http:// or https://")

    async def url_generator():
        try:
            yield {"event": "progress", "data": json.dumps({"phase": "loading", "message": f"Fetching {req.url}..."})}
            
            doc = await asyncio.to_thread(load_url, req.url)
            
            yield {"event": "progress", "data": json.dumps({"phase": "chunking", "message": f"Chunking URL (strategy: {req.strategy})..."})}

            metadata = {"filename": doc["filename"], "doc_id": doc["id"], "source_url": req.url}

            if req.strategy == "semantic":
                chunks = await asyncio.to_thread(
                    chunk_document, doc["content"], strategy="semantic",
                    embeddings_fn=embed_for_semantic_chunking, metadata=metadata
                )
            else:
                chunks = await asyncio.to_thread(
                    chunk_document, doc["content"], strategy=req.strategy,
                    chunk_size=req.chunk_size, overlap=req.chunk_overlap, metadata=metadata
                )

            chunk_texts = [c["text"] for c in chunks]
            embeddings = []
            
            async for progress in embed_batch_async(chunk_texts):
                embeddings.append(progress["embedding"])
                yield {
                    "event": "progress",
                    "data": json.dumps({
                        "phase": "embedding",
                        "current": progress["current"],
                        "total": progress["total"],
                        "message": f"Embedding chunks: {progress['current']} / {progress['total']}"
                    })
                }

            yield {"event": "progress", "data": json.dumps({"phase": "saving", "message": "Saving to Vector DB..."})}

            added = await asyncio.to_thread(
                add_chunks, chunks, embeddings, req.strategy,
                chunk_size=req.chunk_size if req.strategy == "fixed" else None,
                doc_id=doc["id"],
            )

            yield {
                "event": "done",
                "data": json.dumps({
                    "status": "success",
                    "document": {
                        "id": doc["id"],
                        "filename": doc["filename"],
                        "file_type": doc["file_type"],
                        "char_count": doc["char_count"],
                        "chunk_count": added,
                        "strategy": req.strategy,
                        "chunk_size": req.chunk_size if req.strategy == "fixed" else None,
                    }
                })
            }

        except Exception as e:
            logger.error(f"URL Upload error: {e}")
            yield {"event": "error", "data": json.dumps({"error": str(e)})}

    return EventSourceResponse(url_generator())


@router.post("/upload-multi-strategy")
async def upload_multi_strategy(
    file: UploadFile = File(...),
):
    """
    Upload a document and index it with ALL strategies and multiple
    chunk sizes. Used for benchmarking.
    """
    ext = os.path.splitext(file.filename)[1].lower()
    valid_exts = {".pdf"} | TEXT_EXTENSIONS | set(CODE_EXTENSIONS.keys())
    if ext not in valid_exts:
        raise HTTPException(status_code=400, detail=f"Unsupported: {ext}")

    try:
        file_bytes = await file.read()
        filepath = save_upload(file.filename, file_bytes)
        doc = load_file(filepath)

        metadata = {"filename": doc["filename"], "doc_id": doc["id"]}
        results = []

        # Fixed chunking with multiple sizes
        for size in [200, 500, 1000]:
            chunks = chunk_document(
                doc["content"],
                strategy="fixed",
                chunk_size=size,
                overlap=size // 10,
                metadata=metadata,
            )
            embeddings = embed_batch([c["text"] for c in chunks])
            added = add_chunks(
                chunks, embeddings, "fixed", chunk_size=size, doc_id=doc["id"]
            )
            results.append({
                "strategy": f"fixed_{size}",
                "chunks": added,
            })

        # Semantic chunking
        chunks = chunk_document(
            doc["content"],
            strategy="semantic",
            embeddings_fn=embed_for_semantic_chunking,
            metadata=metadata,
        )
        embeddings = embed_batch([c["text"] for c in chunks])
        added = add_chunks(chunks, embeddings, "semantic", doc_id=doc["id"])
        results.append({"strategy": "semantic", "chunks": added})

        # Hierarchical chunking
        chunks = chunk_document(
            doc["content"],
            strategy="hierarchical",
            metadata=metadata,
        )
        embeddings = embed_batch([c["text"] for c in chunks])
        added = add_chunks(chunks, embeddings, "hierarchical", doc_id=doc["id"])
        results.append({"strategy": "hierarchical", "chunks": added})

        return {
            "success": True,
            "document_id": doc["id"],
            "filename": doc["filename"],
            "char_count": doc["char_count"],
            "indexing_results": results,
        }

    except Exception as e:
        logger.error(f"Multi-strategy upload error: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/documents")
async def list_documents():
    """List all uploaded documents."""
    files = list_uploaded_files()
    collections = list_collections()
    return {
        "documents": files,
        "collections": collections,
    }


@router.delete("/documents/{filename}")
async def delete_doc(filename: str):
    """Delete a document and its chunks from all collections."""
    # 1. Remove the file from disk
    filepath = os.path.join(UPLOAD_DIR, filename)
    if os.path.exists(filepath):
        os.remove(filepath)

    # 2. Remove all chunks from ChromaDB that belong to this file
    deleted_chunks = 0
    try:
        from backend.retrieval.vector_store import get_client
        client = get_client()
        for coll_info in client.list_collections():
            try:
                coll = client.get_collection(coll_info.name)
                # Find chunks with matching filename metadata
                results = coll.get(where={"filename": filename})
                if results["ids"]:
                    coll.delete(ids=results["ids"])
                    deleted_chunks += len(results["ids"])
                    logger.info(f"Deleted {len(results['ids'])} chunks from {coll_info.name}")
            except Exception as e:
                logger.warning(f"Error cleaning {coll_info.name}: {e}")
    except Exception as e:
        logger.error(f"ChromaDB cleanup error: {e}")

    return {"success": True, "message": f"Deleted {filename}", "chunks_removed": deleted_chunks}


# --------------------------------------------------------------------------
# Query (Streaming SSE)
# --------------------------------------------------------------------------
@router.post("/query")
async def query_stream(request: QueryRequest, db: sqlite3.Connection = Depends(get_session)):
    """
    Ask a question — returns a streaming SSE response.
    
    Events:
      - type: "token"     → a single LLM token
      - type: "sources"   → source citations (after generation)
      - type: "done"      → generation complete
      - type: "error"     → error occurred
    """
    # Manage session and history
    session_id = request.session_id
    history = request.history or []
    
    cursor = db.cursor()
    session_exists = False

    if session_id:
        cursor.execute("SELECT id FROM chatsession WHERE id = ?", (session_id,))
        if cursor.fetchone():
            session_exists = True
            # Override request history with DB history
            cursor.execute("SELECT role, content FROM chatmessage WHERE session_id = ? ORDER BY created_at ASC", (session_id,))
            history = [{"role": row["role"], "text": row["content"]} for row in cursor.fetchall()]
    
    if not session_exists:
        session_id = str(uuid.uuid4())
        now = datetime.datetime.utcnow()
        cursor.execute(
            "INSERT INTO chatsession (id, title, created_at, updated_at) VALUES (?, ?, ?, ?)",
            (session_id, request.question[:50], now, now)
        )
    
    # Save user message
    now = datetime.datetime.utcnow()
    cursor.execute(
        "INSERT INTO chatmessage (id, session_id, role, content, created_at) VALUES (?, ?, ?, ?, ?)",
        (str(uuid.uuid4()), session_id, "user", request.question, now)
    )
    cursor.execute("UPDATE chatsession SET updated_at = ? WHERE id = ?", (now, session_id))
    db.commit()

    async def event_generator():
        full_answer = ""
        # Open a fresh dedicated connection for writes inside the generator.
        # The Depends(get_session) connection closes when the endpoint returns,
        # which is before the generator finishes — this avoids "closed database" errors.
        import sqlite3 as _sqlite3
        from backend.database.db import DB_PATH
        gen_db = _sqlite3.connect(DB_PATH, check_same_thread=False)
        gen_db.row_factory = _sqlite3.Row
        gen_cursor = gen_db.cursor()
        try:
            # 0. Agentic Routing Step (Evaluate raw question FIRST)
            yield {
                "event": "status",
                "data": json.dumps({"message": "Routing query..."}),
            }
            tool = await route_query(request.question, history)
            
            # 1. Query Rewriting (only when searching Vector DB)
            search_query = request.question
            if history and tool == "vector_db":
                yield {
                    "event": "status",
                    "data": json.dumps({"message": "Understanding context..."}),
                }
                search_query = await rewrite_query(request.question, history, model=request.model)
                logger.info(f"Original: {request.question} -> Rewritten: {search_query}")

                if search_query != request.question:
                    yield {
                        "event": "rewrite",
                        "data": json.dumps({"rewritten_query": search_query}),
                    }
            
            if tool == "direct_answer":
                # Bypass vector search
                yield {
                    "event": "status",
                    "data": json.dumps({"message": "Answering directly..."}),
                }
                retrieval_result = {"chunks": []}
                context = ""
                sources = []
            
            elif tool == "web_search":
                yield {
                    "event": "status",
                    "data": json.dumps({"message": "Searching the web..."}),
                }
                
                # Strip the override command if present
                clean_web_query = search_query
                if clean_web_query.lower().startswith("/web "):
                    clean_web_query = clean_web_query[5:].strip()
                    
                web_results = await perform_web_search(clean_web_query)
                
                context = "Web Search Results:\n\n"
                sources = []
                for res in web_results:
                    context += f"Source: {res['title']} ({res['url']})\nSnippet: {res['snippet']}\n\n"
                    sources.append({"source": res['url'], "text": res['snippet'], "similarity": 1.0})
                    
                retrieval_result = {"chunks": sources}
                
            else:
                # HyDE: Generate hypothetical document to improve dense vector search
                yield {
                    "event": "status",
                    "data": json.dumps({"message": "Generating HyDE context..."}),
                }
                expanded_query = await generate_hyde_document(search_query, model=request.model)

                yield {
                    "event": "status",
                    "data": json.dumps({"message": "Searching documents..."}),
                }
                # 1. Retrieve relevant chunks using the HyDE expanded query
                retrieval_result = retrieve(
                    question=expanded_query,
                    strategy=request.strategy,
                    chunk_size=request.chunk_size,
                    top_k=request.top_k,
                    document_filters=request.document_filters,
                )
                context = format_context(retrieval_result)
                sources = get_source_citations(retrieval_result)

            # Send chunk info
            yield {
                "event": "chunks",
                "data": json.dumps({
                    "count": len(retrieval_result["chunks"]),
                    "strategy": request.strategy,
                }),
            }

            # 2. Stream LLM response
            kwargs = {
                "question": request.question,
                "context": context,
                "history": history,
                "model": request.model,
            }
            if tool == "direct_answer":
                kwargs["system_prompt"] = "You are a helpful, friendly, and intelligent AI assistant. Engage conversationally with the user. If they ask for code, write it clearly."
                kwargs["user_prompt"] = request.question
            elif tool == "web_search":
                kwargs["system_prompt"] = "You are a real-time web-enabled assistant. Use the provided web search results to answer the user's question accurately. Cite your sources naturally."

            async for token in stream_generate(**kwargs):
                full_answer += token
                yield {
                    "event": "token",
                    "data": json.dumps({"token": token}),
                }

            # 3. Send sources after generation
            yield {
                "event": "sources",
                "data": json.dumps({"sources": sources}),
            }

            # 4. Save Assistant response to DB
            now = datetime.datetime.utcnow()
            gen_cursor.execute(
                "INSERT INTO chatmessage (id, session_id, role, content, created_at) VALUES (?, ?, ?, ?, ?)",
                (str(uuid.uuid4()), session_id, "assistant", full_answer, now)
            )
            gen_cursor.execute("UPDATE chatsession SET updated_at = ? WHERE id = ?", (now, session_id))
            gen_db.commit()

            # 5. Done signal (send immediately so UI finalizes)
            yield {
                "event": "done",
                "data": json.dumps({"status": "complete", "session_id": session_id}),
            }

            # 6. Faithfulness evaluation (runs after done — UI shows it asynchronously)
            if context and full_answer and tool != "direct_answer":
                try:
                    faithfulness = await check_faithfulness(full_answer, context)
                    relevancy = await check_relevancy(request.question, full_answer)
                    eval_result = {}
                    if faithfulness:
                        eval_result["faithfulness"] = faithfulness
                    if relevancy:
                        eval_result["relevancy"] = relevancy
                    if eval_result:
                        yield {
                            "event": "evaluation",
                            "data": json.dumps(eval_result),
                        }
                except Exception as e:
                    logger.warning(f"Evaluation failed: {e}")

        except Exception as e:
            logger.error(f"Query error: {e}")
            yield {
                "event": "error",
                "data": json.dumps({"error": str(e)}),
            }
        finally:
            gen_db.close()

    return EventSourceResponse(event_generator())


@router.post("/query/sync")
async def query_sync(request: QueryRequest):
    """
    Non-streaming query endpoint (for benchmarks and simple clients).
    """
    import time

    start = time.perf_counter()

    try:
        search_query = request.question
        if request.history:
            search_query = await rewrite_query(request.question, request.history, model=request.model)

        retrieval_result = retrieve(
            question=search_query,
            strategy=request.strategy,
            chunk_size=request.chunk_size,
            top_k=request.top_k,
            document_filters=request.document_filters,
        )

        context = format_context(retrieval_result)
        sources = get_source_citations(retrieval_result)

        # Collect full response
        from backend.generation.llm import generate_sync

        answer = await generate_sync(
            question=request.question,
            context=context,
            history=request.history,
            model=request.model,
        )

        latency = (time.perf_counter() - start) * 1000

        return {
            "answer": answer,
            "chunks": [
                {
                    "id": c["id"],
                    "text": c["text"][:200] + "..." if len(c["text"]) > 200 else c["text"],
                    "similarity": c.get("similarity"),
                }
                for c in retrieval_result["chunks"]
            ],
            "sources": sources,
            "strategy": request.strategy,
            "latency_ms": round(latency, 2),
        }

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# --------------------------------------------------------------------------
# Benchmark
# --------------------------------------------------------------------------
@router.get("/benchmark")
async def run_benchmark_endpoint():
    """
    Run the full benchmark suite across all strategies.
    Returns metrics for comparison.
    """
    try:
        # Run benchmark (now natively async to support HyDE calls to Ollama)
        results = await run_benchmark()
        return results
    except Exception as e:
        logger.error(f"Benchmark error: {e}")
        raise HTTPException(status_code=500, detail=str(e))


# --------------------------------------------------------------------------
# Collections
# --------------------------------------------------------------------------
@router.get("/collections")
async def get_collections():
    """List all ChromaDB collections with counts."""
    return {"collections": list_collections()}


# --------------------------------------------------------------------------
# Chat History
# --------------------------------------------------------------------------
@router.get("/chat/sessions")
async def get_chat_sessions(db: sqlite3.Connection = Depends(get_session)):
    """List all chat sessions."""
    cursor = db.cursor()
    cursor.execute("SELECT id, title, created_at, updated_at FROM chatsession ORDER BY updated_at DESC")
    sessions = [{"id": row["id"], "title": row["title"], "created_at": row["created_at"], "updated_at": row["updated_at"]} for row in cursor.fetchall()]
    return {"sessions": sessions}


@router.get("/chat/sessions/{session_id}")
async def get_chat_messages(session_id: str, db: sqlite3.Connection = Depends(get_session)):
    """Get messages for a specific session."""
    cursor = db.cursor()
    cursor.execute("SELECT id, title, created_at, updated_at FROM chatsession WHERE id = ?", (session_id,))
    session = cursor.fetchone()
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")
    
    session_data = {"id": session["id"], "title": session["title"], "created_at": session["created_at"], "updated_at": session["updated_at"]}
    
    cursor.execute("SELECT id, role, content, created_at FROM chatmessage WHERE session_id = ? ORDER BY created_at ASC", (session_id,))
    messages = [{"id": row["id"], "role": row["role"], "content": row["content"], "created_at": row["created_at"]} for row in cursor.fetchall()]
    
    return {"session": session_data, "messages": messages}


@router.delete("/chat/sessions/{session_id}")
async def delete_chat_session(session_id: str, db: sqlite3.Connection = Depends(get_session)):
    """Delete a chat session and all its messages."""
    cursor = db.cursor()
    cursor.execute("SELECT id FROM chatsession WHERE id = ?", (session_id,))
    if not cursor.fetchone():
        raise HTTPException(status_code=404, detail="Session not found")
    cursor.execute("DELETE FROM chatmessage WHERE session_id = ?", (session_id,))
    cursor.execute("DELETE FROM chatsession WHERE id = ?", (session_id,))
    db.commit()
    return {"success": True}


@router.patch("/chat/sessions/{session_id}")
async def rename_chat_session(session_id: str, body: dict, db: sqlite3.Connection = Depends(get_session)):
    """Rename a chat session."""
    title = body.get("title", "").strip()
    if not title:
        raise HTTPException(status_code=400, detail="Title cannot be empty")
    cursor = db.cursor()
    cursor.execute("SELECT id FROM chatsession WHERE id = ?", (session_id,))
    if not cursor.fetchone():
        raise HTTPException(status_code=404, detail="Session not found")
    cursor.execute("UPDATE chatsession SET title = ? WHERE id = ?", (title, session_id))
    db.commit()
    return {"success": True, "title": title}


# --------------------------------------------------------------------------
# Chat Export
# --------------------------------------------------------------------------
@router.get("/chat/sessions/{session_id}/export")
async def export_chat(session_id: str, db: sqlite3.Connection = Depends(get_session)):
    """Export a chat session as markdown with citations."""
    cursor = db.cursor()
    cursor.execute("SELECT id, title, created_at FROM chatsession WHERE id = ?", (session_id,))
    session = cursor.fetchone()
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")

    cursor.execute(
        "SELECT role, content, created_at FROM chatmessage WHERE session_id = ? ORDER BY created_at ASC",
        (session_id,)
    )
    messages = cursor.fetchall()

    title = session["title"] or "Untitled Chat"
    created = session["created_at"]

    md = f"# {title}\n\n"
    md += f"*Exported from Nexus • {created}*\n\n---\n\n"

    for msg in messages:
        role = "**You**" if msg["role"] == "user" else "**Nexus**"
        md += f"{role}\n\n{msg['content']}\n\n---\n\n"

    from fastapi.responses import Response
    return Response(
        content=md,
        media_type="text/markdown",
        headers={
            "Content-Disposition": f'attachment; filename="{title.replace(" ", "_")}.md"'
        },
    )

