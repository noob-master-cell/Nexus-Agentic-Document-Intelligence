"""
FastAPI application entry point for the Local RAG Document Q&A system.
"""
import os
import logging
from contextlib import asynccontextmanager

import httpx
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse

from backend.config import OLLAMA_HOST, UPLOAD_DIR, BASE_DIR
from backend.api.routes import router
from backend.database.db import create_db_and_tables

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Startup/shutdown lifecycle — verify Ollama connectivity."""
    # Startup
    os.makedirs(UPLOAD_DIR, exist_ok=True)
    create_db_and_tables()
    try:
        async with httpx.AsyncClient(timeout=5.0) as client:
            resp = await client.get(f"{OLLAMA_HOST}/api/tags")
            resp.raise_for_status()
            models = [m["name"] for m in resp.json().get("models", [])]
            logger.info(f"✅ Ollama connected — available models: {models}")
    except Exception as e:
        logger.warning(
            f"⚠️  Could not connect to Ollama at {OLLAMA_HOST}: {e}. "
            "Make sure Ollama is running."
        )
    yield
    # Shutdown
    logger.info("Server shutting down.")


app = FastAPI(
    title="Local RAG Document Q&A",
    description="Privacy-first document Q&A — everything runs locally.",
    version="1.0.0",
    lifespan=lifespan,
)

# CORS for local development
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# API routes
app.include_router(router, prefix="/api")

# Serve React production build (frontend/dist)
frontend_dist = str(BASE_DIR / "frontend" / "dist")
if os.path.isdir(frontend_dist):
    app.mount("/assets", StaticFiles(directory=os.path.join(frontend_dist, "assets")), name="assets")

    @app.get("/{path:path}")
    async def serve_frontend(path: str = ""):
        """Serve React SPA — all non-API routes return index.html."""
        file_path = os.path.join(frontend_dist, path)
        if path and os.path.isfile(file_path):
            return FileResponse(file_path)
        return FileResponse(os.path.join(frontend_dist, "index.html"))
else:
    @app.get("/")
    async def serve_frontend_dev():
        return {"message": "Frontend not built. Run 'npm run build' in frontend/ or use Vite dev server at http://localhost:5173"}
