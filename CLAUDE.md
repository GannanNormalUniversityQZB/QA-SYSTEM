# CLAUDE.md

## Project Overview

nlp-qa is a local QA system built with Flask, providing:
- RAG-based question answering against documents in `docs/rag/`
- Local LLM inference via Ollama (qwen3:8b, qwen2.5:0.5b)
- Web chat interface with session management
- Real-time streaming of LLM thinking and answer tokens

## Environment

- **Python**: 3.10 (`py -3.10`)
- **Ollama**: running at `http://localhost:11434` with models `qwen3:8b`, `qwen2.5:0.5b`, `nomic-embed-text`
- **Entry point**: `app.py` — `py -3.10 app.py`
- **Default port**: `http://localhost:5000`

## Project Structure

```
nlp-qa/
├── app.py                  # Flask entry, auto-index on startup
├── config.py               # Ollama URL, model names, paths, chunk settings
├── requirements.txt
├── src/
│   ├── routes/api.py       # All REST + SSE endpoints
│   ├── session/            # SQLite session & message persistence
│   │   ├── models.py       # Schema + migrations
│   │   └── manager.py      # CRUD: session, message, pin, rename
│   ├── rag/                # Retrieval-Augmented Generation
│   │   ├── loader.py       # Load .txt/.md/.pdf/.docx/.doc
│   │   ├── chunker.py      # Paragraph → sentence → char splitting
│   │   ├── embedder.py     # OllamaEmbeddingFunction → ChromaDB
│   │   └── retriever.py    # Top-K similarity search
│   └── llm/client.py       # Ollama HTTP: generate() + generate_stream()
├── static/
│   ├── css/style.css       # Full app styles
│   └── js/app.js           # SPA: sessions, chat, streaming SSE
├── templates/index.html    # Jinja2 template
├── data/                   # Auto-created: sessions.db, chroma/
└── docs/
    ├── rag/                # User documents for RAG
    ├── design/需求分析.md   # Requirements spec
    └── report/             # Iteration reports
```

## Key Conventions

### API Design
- All responses: `{"code": 0/1, "data": {...}, "msg": "..."}` 
- Session endpoints: CRUD + pin + rename
- `/api/ask` — non-streaming (backward compat)
- `/api/ask/stream` — SSE streaming (thinking + answer tokens + done event)
- Model list: `GET /api/models`

### RAG Pipeline
- Always retrieves from knowledge base; LLM decides relevance via unified `SYSTEM_PROMPT`
- ChromaDB stores embeddings (nomic-embed-text via Ollama, 768-dim)
- `RAG_TOP_K = 3` (config.py)
- Auto-index on startup (in `__main__` before `app.run()`)

### Session Storage
- SQLite with WAL mode, foreign keys ON
- Auto-migration for new columns (try/except ALTER TABLE)
- Sessions sorted: `pinned DESC, pinned_at DESC, updated_at DESC`

### Frontend
- Vanilla JS SPA, no build tools
- `marked.js` from CDN for Markdown rendering
- Custom dropdown component (`.custom-select`) for model selection
- SSE consumed via `fetch` + `ReadableStream`
- Thinking panel: auto-expanded during streaming, collapsible after

### Model Selection
- Custom dropdown in `.input-wrapper`, NOT native `<select>`
- State tracked in `state.selectedModel`
- Options hover color: `#FFDEAD`; button hover: `#D3D3D3`

### Common Commands
```bash
py -3.10 app.py                          # Start server
curl -X POST http://localhost:5000/api/reindex   # Manual reindex
```

### Known Issues
- `use_reloader=False` — Flask reloader breaks ChromaDB auto-index
- Auto-index blocks startup for ~60-70s (Ollama embedding 20+ chunks)
- `onnxruntime` pinned to 1.18.0 for Windows DLL compatibility
