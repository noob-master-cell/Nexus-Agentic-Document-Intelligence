#!/bin/bash
set -e

echo "🔒 Local RAG Document Q&A System"
echo "================================="
echo ""

# Check for Ollama
if ! command -v ollama &> /dev/null; then
    echo "❌ Ollama is not installed."
    echo "   Install it from: https://ollama.com/download"
    echo "   Then run: ollama pull nomic-embed-text && ollama pull llama3.2:3b"
    exit 1
fi

# Check if Ollama is running
if ! curl -s http://localhost:11434/api/tags > /dev/null 2>&1; then
    echo "⚠️  Ollama is not running. Starting it..."
    ollama serve &
    sleep 3
fi

# Check for required models
echo "📦 Checking models..."
if ! ollama list | grep -q "nomic-embed-text"; then
    echo "   Pulling nomic-embed-text..."
    ollama pull nomic-embed-text
fi
if ! ollama list | grep -q "llama3.2:3b"; then
    echo "   Pulling llama3.2:3b..."
    ollama pull llama3.2:3b
fi
echo "✅ Models ready"

# Set up virtual environment
if [ ! -d "venv" ]; then
    echo ""
    echo "📦 Creating virtual environment..."
    python3 -m venv venv
fi

source venv/bin/activate

echo "📦 Installing dependencies..."
pip install -q -r requirements.txt

# Create uploads directory
mkdir -p uploads

# Copy .env if not exists
if [ ! -f ".env" ]; then
    cp .env.example .env
    echo "📝 Created .env from .env.example"
fi

echo ""
echo "🚀 Starting server at http://localhost:8000"
echo "   Press Ctrl+C to stop"
echo ""

python3 -m uvicorn backend.main:app --host 0.0.0.0 --port 8000 --reload
