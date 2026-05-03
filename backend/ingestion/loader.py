"""
Document loader — extracts text from PDF, TXT, Markdown, and source code files.
"""
import os
import uuid
from pathlib import Path
from typing import List, Dict, Any

from pypdf import PdfReader
import httpx
import re

from backend.config import UPLOAD_DIR

def _strip_html(html_content: str) -> str:
    """A simple HTML stripper without beautifulsoup."""
    # Remove scripts and styles
    text = re.sub(r'<(script|style).*?>.*?</\1>', ' ', html_content, flags=re.IGNORECASE | re.DOTALL)
    # Remove all HTML tags
    text = re.sub(r'<[^>]+>', ' ', text)
    # Decode basic HTML entities
    text = text.replace('&nbsp;', ' ').replace('&lt;', '<').replace('&gt;', '>').replace('&amp;', '&').replace('&quot;', '"')
    # Collapse whitespace
    text = re.sub(r'\s+', ' ', text).strip()
    return text

def load_url(url: str) -> Dict[str, Any]:
    """
    Fetch a webpage, extract its text, and return a document dict.
    """
    try:
        headers = {
            "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
        }
        response = httpx.get(url, headers=headers, timeout=10.0, follow_redirects=True)
        response.raise_for_status()
    except Exception as e:
        raise ValueError(f"Failed to fetch URL: {e}")

    content = _strip_html(response.text)
    if not content:
        raise ValueError("Could not extract any text from the URL.")

    doc_id = str(uuid.uuid4())
    # Create a safe filename from the URL
    safe_name = re.sub(r'[^a-zA-Z0-9]', '_', url.split('://')[-1][:30]) + ".url"

    return {
        "id": doc_id,
        "filename": safe_name,
        "content": content,
        "file_type": "url",
        "pages": [{"page_number": 1, "content": content}],
        "char_count": len(content),
    }


# Supported code file extensions → language name
CODE_EXTENSIONS: Dict[str, str] = {
    ".py":    "python",
    ".js":    "javascript",
    ".jsx":   "javascript",
    ".ts":    "typescript",
    ".tsx":   "typescript",
    ".java":  "java",
    ".cpp":   "cpp",
    ".cc":    "cpp",
    ".c":     "c",
    ".h":     "c",
    ".hpp":   "cpp",
    ".cs":    "csharp",
    ".go":    "go",
    ".rs":    "rust",
    ".rb":    "ruby",
    ".php":   "php",
    ".swift": "swift",
    ".kt":    "kotlin",
    ".scala": "scala",
    ".r":     "r",
    ".sh":    "bash",
    ".yaml":  "yaml",
    ".yml":   "yaml",
    ".json":  "json",
    ".toml":  "toml",
    ".sql":   "sql",
    ".html":  "html",
    ".css":   "css",
    ".vue":   "vue",
    ".svelte":"svelte",
}

TEXT_EXTENSIONS = {".txt", ".md", ".markdown"}


def load_file(filepath: str) -> Dict[str, Any]:
    """
    Load a single file and extract its text content.
    
    Returns:
        dict with keys: id, filename, content, file_type, pages (for PDFs),
                        language (for code files)
    """
    path = Path(filepath)
    ext = path.suffix.lower()
    filename = path.name
    doc_id = str(uuid.uuid4())

    if ext == ".pdf":
        return _load_pdf(filepath, filename, doc_id)
    elif ext in TEXT_EXTENSIONS:
        return _load_text(filepath, filename, doc_id, ext)
    elif ext in CODE_EXTENSIONS:
        return _load_code(filepath, filename, doc_id, ext)
    else:
        supported = ".pdf, .txt, .md, " + ", ".join(sorted(CODE_EXTENSIONS.keys()))
        raise ValueError(f"Unsupported file type: {ext}. Supported: {supported}")


def _load_pdf(filepath: str, filename: str, doc_id: str) -> Dict[str, Any]:
    """Extract text from a PDF file, page by page."""
    reader = PdfReader(filepath)
    pages = []
    full_text = []

    for i, page in enumerate(reader.pages):
        text = page.extract_text() or ""
        text = text.strip()
        if text:
            pages.append({"page_number": i + 1, "content": text})
            full_text.append(text)

    return {
        "id": doc_id,
        "filename": filename,
        "content": "\n\n".join(full_text),
        "file_type": "pdf",
        "pages": pages,
        "char_count": sum(len(t) for t in full_text),
    }


def _load_text(
    filepath: str, filename: str, doc_id: str, ext: str
) -> Dict[str, Any]:
    """Load a plain text or markdown file."""
    with open(filepath, "r", encoding="utf-8") as f:
        content = f.read().strip()

    return {
        "id": doc_id,
        "filename": filename,
        "content": content,
        "file_type": ext.lstrip("."),
        "pages": [{"page_number": 1, "content": content}],
        "char_count": len(content),
    }


def _load_code(
    filepath: str, filename: str, doc_id: str, ext: str
) -> Dict[str, Any]:
    """
    Load a source code file.
    Preserves original formatting and attaches language metadata.
    """
    language = CODE_EXTENSIONS.get(ext, "text")
    with open(filepath, "r", encoding="utf-8", errors="replace") as f:
        content = f.read()

    return {
        "id": doc_id,
        "filename": filename,
        "content": content,
        "file_type": "code",
        "language": language,
        "pages": [{"page_number": 1, "content": content}],
        "char_count": len(content),
    }


def save_upload(filename: str, file_bytes: bytes) -> str:
    """
    Save an uploaded file to the uploads directory.
    Returns the full path to the saved file.
    """
    os.makedirs(UPLOAD_DIR, exist_ok=True)
    # Prevent name collisions
    unique_name = f"{uuid.uuid4().hex[:8]}_{filename}"
    filepath = os.path.join(UPLOAD_DIR, unique_name)
    with open(filepath, "wb") as f:
        f.write(file_bytes)
    return filepath


def list_uploaded_files() -> List[Dict[str, Any]]:
    """List all files in the uploads directory."""
    os.makedirs(UPLOAD_DIR, exist_ok=True)
    files = []
    for fname in os.listdir(UPLOAD_DIR):
        fpath = os.path.join(UPLOAD_DIR, fname)
        if os.path.isfile(fpath):
            files.append({
                "filename": fname,
                "path": fpath,
                "size_bytes": os.path.getsize(fpath),
            })
    return files
