import os
import re
from config import RAG_DOCS_DIR

try:
    from PyPDF2 import PdfReader
    HAS_PDF = True
except ImportError:
    HAS_PDF = False

try:
    from docx import Document
    HAS_DOCX = True
except ImportError:
    HAS_DOCX = False


def load_documents(docs_dir=None):
    """Load all supported documents from the given directory."""
    docs_dir = docs_dir or RAG_DOCS_DIR
    if not os.path.isdir(docs_dir):
        return []

    documents = []
    for filename in sorted(os.listdir(docs_dir)):
        filepath = os.path.join(docs_dir, filename)
        if os.path.isfile(filepath):
            content = _parse_file(filepath)
            if content and content.strip():
                documents.append({"filename": filename, "content": content.strip()})
    return documents


def _parse_file(filepath):
    ext = os.path.splitext(filepath)[1].lower()
    if ext == ".txt":
        with open(filepath, "r", encoding="utf-8", errors="replace") as f:
            return f.read()
    if ext == ".md":
        with open(filepath, "r", encoding="utf-8", errors="replace") as f:
            return _strip_markdown(f.read())
    if ext == ".pdf" and HAS_PDF:
        reader = PdfReader(filepath)
        return "\n".join(p.extract_text() or "" for p in reader.pages)
    if ext == ".docx" and HAS_DOCX:
        doc = Document(filepath)
        return "\n".join(p.text for p in doc.paragraphs)
    return None


def _strip_markdown(text):
    # Remove code blocks, images, and links while keeping text
    text = re.sub(r"```[\s\S]*?```", "", text)
    text = re.sub(r"!\[.*?\]\(.*?\)", "", text)
    text = re.sub(r"\[([^\]]*)\]\(.*?\)", r"\1", text)
    text = re.sub(r"[#*>`|~_]", "", text)
    return text
