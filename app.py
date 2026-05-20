import sys
from flask import Flask, render_template
from src.session.models import init_db
from src.routes.api import api
from src.rag.loader import load_documents
from src.rag.chunker import split_text
from src.rag.embedder import index_documents
from config import RAG_DOCS_DIR


def do_auto_index():
    """Auto-index all documents in RAG docs directory."""
    documents = load_documents(RAG_DOCS_DIR)
    if not documents:
        print(f"[RAG] No documents found in {RAG_DOCS_DIR}", flush=True)
        return 0
    data = []
    for doc in documents:
        chunks = split_text(doc["content"])
        data.append({"filename": doc["filename"], "chunks": chunks})
    count = index_documents(data)
    print(f"[RAG] Auto-indexed {len(documents)} documents -> {count} chunks", flush=True)
    return count


def create_app():
    app = Flask(__name__)
    app.register_blueprint(api)

    with app.app_context():
        init_db()

    @app.route("/")
    def index():
        return render_template("index.html")

    return app


if __name__ == "__main__":
    print("[RAG] Starting auto-index...", flush=True)
    try:
        do_auto_index()
    except Exception as e:
        print(f"[RAG] Auto-index failed: {e}", flush=True)

    app = create_app()
    app.run(host="0.0.0.0", port=5000, debug=True, use_reloader=False)
