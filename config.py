import os

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

OLLAMA_BASE_URL = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")
OLLAMA_MODELS = ["qwen3:8b", "qwen2.5:0.5b"]
OLLAMA_EMBEDDING_MODEL = "nomic-embed-text"
DEFAULT_MODEL = "qwen3:8b"
DEFAULT_MODE = "rag"

RAG_DOCS_DIR = os.path.join(BASE_DIR, "docs", "rag")
CHROMA_PERSIST_DIR = os.path.join(BASE_DIR, "data", "chroma")
DB_PATH = os.path.join(BASE_DIR, "data", "sessions.db")

CHUNK_SIZE = 500
CHUNK_OVERLAP = 50
RAG_TOP_K = 3
