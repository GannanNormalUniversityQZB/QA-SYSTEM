import json

from flask import Blueprint, request, jsonify, Response, stream_with_context
from src.session.manager import (
    create_session,
    get_sessions,
    get_session,
    delete_session,
    add_message,
    rename_session,
    pin_session,
)
from src.rag.loader import load_documents
from src.rag.chunker import split_text
from src.rag.embedder import index_documents, get_collection
from src.rag.retriever import retrieve
from src.llm.client import generate, generate_stream, check_ollama
from config import RAG_DOCS_DIR

api = Blueprint("api", __name__)

SYSTEM_PROMPT = (
    "你是一个智能问答助手。系统可能会为你提供来自本地知识库的参考文档。"
    "你需要自行判断这些参考文档与用户问题的相关性：\n"
    "1. 如果参考文档与问题相关，请基于文档内容回答，并在答案中注明信息来源。\n"
    "2. 如果参考文档与问题无关或没有参考文档，请基于你的知识直接回答。\n"
    "回答要准确、清晰、有帮助，使用中文。"
)


@api.route("/api/ask", methods=["POST"])
def ask():
    data = request.get_json(silent=True) or {}
    question = (data.get("question") or "").strip()
    if not question:
        return jsonify({"code": 1, "msg": "问题不能为空"}), 400

    model = data.get("model", "qwen3:8b")
    session_id = _get_or_create_session(data.get("session_id", ""))

    add_message(session_id, "user", question)
    prompt, system, sources = _build_prompt(question)

    result = generate(prompt, model=model, system=system)
    answer = result["response"]
    thinking = result.get("thinking", "")

    msg = add_message(
        session_id, "assistant", answer,
        model=model, sources=sources, thinking=thinking,
    )

    resp_data = {
        "answer": answer,
        "model": model,
        "session_id": session_id,
        "message_id": msg["message_id"],
        "sources": sources,
    }
    if thinking:
        resp_data["thinking"] = thinking

    return jsonify({"code": 0, "data": resp_data})


def _build_prompt(question):
    """Always retrieve from knowledge base. LLM decides relevance."""
    sources = []
    try:
        sources = retrieve(question)
    except Exception:
        sources = []
    if sources:
        context = "\n\n---\n\n".join(
            f"[来源: {s['document']}]\n{s['snippet']}" for s in sources
        )
        prompt = f"参考文档：\n\n{context}\n\n用户问题：{question}"
    else:
        prompt = question
    system = SYSTEM_PROMPT
    return prompt, system, sources


def _get_or_create_session(session_id):
    """Ensure a session exists, creating one if needed."""
    if not session_id:
        session = create_session()
        return session["session_id"]
    if get_session(session_id) is None:
        session = create_session()
        return session["session_id"]
    return session_id


@api.route("/api/ask/stream", methods=["POST"])
def ask_stream():
    data = request.get_json(silent=True) or {}
    question = (data.get("question") or "").strip()
    if not question:
        return jsonify({"code": 1, "msg": "问题不能为空"}), 400

    model = data.get("model", "qwen3:8b")
    session_id = _get_or_create_session(data.get("session_id", ""))

    add_message(session_id, "user", question)
    prompt, system, sources = _build_prompt(question)

    def generate_sse():
        thinking_parts = []
        answer_parts = []

        try:
            for chunk in generate_stream(prompt, model=model, system=system):
                t = chunk.get("thinking", "")
                r = chunk.get("response", "")
                if t:
                    thinking_parts.append(t)
                    yield f"event: thinking\ndata: {_sse_data(t)}\n\n"
                if r:
                    answer_parts.append(r)
                    yield f"event: answer\ndata: {_sse_data(r)}\n\n"

            full_thinking = "".join(thinking_parts)
            full_answer = "".join(answer_parts)

            msg = add_message(
                session_id, "assistant", full_answer,
                model=model, sources=sources, thinking=full_thinking,
            )

            done_data = json.dumps({
                "thinking": full_thinking,
                "answer": full_answer,
                "message_id": msg["message_id"],
                "session_id": session_id,
                "sources": sources,
            }, ensure_ascii=False)
            yield f"event: done\ndata: {done_data}\n\n"

        except Exception as e:
            yield f"event: error\ndata: {_sse_data(str(e))}\n\n"

    return Response(
        stream_with_context(generate_sse()),
        content_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
            "Connection": "keep-alive",
        },
    )


def _sse_data(s):
    """Escape a string for SSE data field (replace newlines in data)."""
    return s.replace("\n", "\\n")


@api.route("/api/models", methods=["GET"])
def list_models():
    return jsonify(
        {
            "code": 0,
            "data": {
                "models": ["qwen3:8b", "qwen2.5:0.5b"],
            },
        }
    )


@api.route("/api/sessions", methods=["POST"])
def new_session():
    data = request.get_json(silent=True) or {}
    title = data.get("title", "")
    session = create_session(title)
    return jsonify({"code": 0, "data": session})


@api.route("/api/sessions", methods=["GET"])
def list_sessions():
    sessions = get_sessions()
    return jsonify({"code": 0, "data": {"sessions": sessions}})


@api.route("/api/sessions/<session_id>", methods=["GET"])
def get_session_detail(session_id):
    session = get_session(session_id)
    if session is None:
        return jsonify({"code": 1, "msg": "会话不存在"}), 404
    return jsonify({"code": 0, "data": session})


@api.route("/api/sessions/<session_id>", methods=["DELETE"])
def remove_session(session_id):
    if delete_session(session_id):
        return jsonify({"code": 0, "data": {"message": "Session deleted"}})
    return jsonify({"code": 1, "msg": "会话不存在"}), 404


@api.route("/api/sessions/<session_id>/pin", methods=["PUT"])
def toggle_pin(session_id):
    data = request.get_json(silent=True) or {}
    pinned = data.get("pinned", False)
    if pin_session(session_id, pinned):
        action = "pinned" if pinned else "unpinned"
        return jsonify({"code": 0, "data": {"message": f"Session {action}"}})
    return jsonify({"code": 1, "msg": "会话不存在"}), 404


@api.route("/api/sessions/<session_id>/rename", methods=["PUT"])
def rename(session_id):
    data = request.get_json(silent=True) or {}
    title = (data.get("title") or "").strip()
    if not title:
        return jsonify({"code": 1, "msg": "标题不能为空"}), 400
    if rename_session(session_id, title):
        return jsonify({"code": 0, "data": {"title": title}})
    return jsonify({"code": 1, "msg": "会话不存在"}), 404


@api.route("/api/reindex", methods=["POST"])
def reindex():
    documents = load_documents(RAG_DOCS_DIR)
    indexed = 0
    if documents:
        data = []
        for doc in documents:
            chunks = split_text(doc["content"])
            data.append({"filename": doc["filename"], "chunks": chunks})
        get_collection()
        indexed = index_documents(data)
    return jsonify(
        {
            "code": 0,
            "data": {
                "message": "Reindex completed",
                "document_count": len(documents),
                "chunk_count": indexed,
            },
        }
    )


@api.route("/api/health", methods=["GET"])
def health():
    ollama_ok = check_ollama()
    try:
        col = get_collection()
        doc_count = col.count()
        vector_ok = True
    except Exception:
        doc_count = 0
        vector_ok = False

    return jsonify(
        {
            "code": 0,
            "data": {
                "status": "ok",
                "ollama": "connected" if ollama_ok else "disconnected",
                "vector_db": "ready" if vector_ok else "unavailable",
                "documents": doc_count,
            },
        }
    )
