import json
import uuid
from src.session.models import get_db, now_iso


def create_session(title=None):
    session_id = str(uuid.uuid4())
    title = (title or "").strip()
    conn = get_db()
    conn.execute(
        "INSERT INTO sessions (id, title, created_at, updated_at) VALUES (?, ?, ?, ?)",
        (session_id, title, now_iso(), now_iso()),
    )
    conn.commit()
    conn.close()
    return {
        "session_id": session_id,
        "title": title,
        "created_at": now_iso(),
        "message_count": 0,
    }


def get_sessions():
    conn = get_db()
    rows = conn.execute("""
        SELECT s.id, s.title, s.created_at, s.updated_at,
               (SELECT COUNT(*) FROM messages m WHERE m.session_id = s.id) AS message_count,
               COALESCE(s.pinned, 0) AS pinned
        FROM sessions s
        ORDER BY s.pinned DESC, s.pinned_at DESC, s.updated_at DESC
    """).fetchall()
    conn.close()
    return [
        {
            "session_id": r["id"],
            "title": r["title"],
            "created_at": r["created_at"],
            "updated_at": r["updated_at"],
            "message_count": r["message_count"],
            "pinned": bool(r["pinned"]),
        }
        for r in rows
    ]


def get_session(session_id):
    conn = get_db()
    session = conn.execute(
        "SELECT id, title, created_at, updated_at FROM sessions WHERE id = ?",
        (session_id,),
    ).fetchone()
    if not session:
        conn.close()
        return None
    messages = conn.execute(
        "SELECT id, role, content, model, mode, sources, thinking, created_at "
        "FROM messages WHERE session_id = ? ORDER BY created_at ASC",
        (session_id,),
    ).fetchall()
    conn.close()
    result_messages = []
    for m in messages:
        msg = {
            "message_id": m["id"],
            "role": m["role"],
            "content": m["content"],
            "model": m["model"],
            "mode": m["mode"],
            "sources": json.loads(m["sources"]) if m["sources"] else [],
            "created_at": m["created_at"],
        }
        thinking = ""
        try:
            thinking = m["thinking"] or ""
        except (KeyError, IndexError):
            pass
        if thinking:
            msg["thinking"] = thinking
        result_messages.append(msg)
    return {
        "session_id": session["id"],
        "title": session["title"],
        "messages": result_messages,
    }


def delete_session(session_id):
    conn = get_db()
    conn.execute("DELETE FROM sessions WHERE id = ?", (session_id,))
    deleted = conn.total_changes > 0
    conn.commit()
    conn.close()
    return deleted


def add_message(session_id, role, content, model="", mode="", sources=None, thinking=""):
    message_id = str(uuid.uuid4())
    sources_json = json.dumps(sources or [], ensure_ascii=False)
    thinking_val = thinking or ""
    conn = get_db()
    conn.execute(
        "INSERT INTO messages (id, session_id, role, content, model, mode, sources, thinking, created_at) "
        "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
        (message_id, session_id, role, content, model, mode, sources_json, thinking_val, now_iso()),
    )
    conn.execute(
        "UPDATE sessions SET updated_at = ? WHERE id = ?",
        (now_iso(), session_id),
    )
    # auto-set title from first user message
    session = conn.execute("SELECT title FROM sessions WHERE id = ?", (session_id,)).fetchone()
    if session and not session["title"] and role == "user":
        title = content[:20].replace("\n", " ")
        conn.execute("UPDATE sessions SET title = ? WHERE id = ?", (title, session_id))
    conn.commit()
    conn.close()
    result = {
        "message_id": message_id,
        "role": role,
        "content": content,
        "model": model,
        "mode": mode,
        "sources": sources or [],
        "created_at": now_iso(),
    }
    if thinking_val:
        result["thinking"] = thinking_val
    return result


def rename_session(session_id, title):
    title = (title or "").strip()
    if not title:
        return False
    conn = get_db()
    conn.execute(
        "UPDATE sessions SET title = ?, updated_at = ? WHERE id = ?",
        (title, now_iso(), session_id),
    )
    updated = conn.total_changes > 0
    conn.commit()
    conn.close()
    return updated


def pin_session(session_id, pinned):
    conn = get_db()
    pinned_val = 1 if pinned else 0
    pinned_at = now_iso() if pinned else ""
    conn.execute(
        "UPDATE sessions SET pinned = ?, pinned_at = ?, updated_at = ? WHERE id = ?",
        (pinned_val, pinned_at, now_iso(), session_id),
    )
    updated = conn.total_changes > 0
    conn.commit()
    conn.close()
    return updated
