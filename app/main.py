"""SupportPilot API: chat endpoint for the widget + admin APIs for the dashboard."""
from __future__ import annotations

import json
import time
from collections import Counter, defaultdict, deque
from contextlib import asynccontextmanager
from datetime import datetime, timedelta, timezone

from fastapi import FastAPI, File, HTTPException, Request, UploadFile
from fastapi.concurrency import run_in_threadpool
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import db
from .agent import SupportAgent
from .config import ROOT, settings
from .ingest import fetch_url, ingest, read_file
from .retrieval import HybridRetriever

STATIC = ROOT / "static"
state: dict = {}


@asynccontextmanager
async def lifespan(_: FastAPI):
    db.init_db()
    state["retriever"] = HybridRetriever()
    state["agent"] = SupportAgent(state["retriever"])
    yield


app = FastAPI(title="SupportPilot", version="1.0.0", lifespan=lifespan)
app.add_middleware(CORSMiddleware, allow_origins=settings.cors_origins, allow_methods=["*"], allow_headers=["*"])
app.mount("/static", StaticFiles(directory=STATIC), name="static")

_hits: dict[str, deque] = defaultdict(deque)


@app.middleware("http")
async def guard(request: Request, call_next):
    path, method = request.url.path, request.method
    if settings.read_only and method in {"POST", "DELETE", "PATCH"} and path != "/api/chat":
        return JSONResponse({"detail": "This public demo is read-only. Run it locally to manage the knowledge base."}, 403)
    if settings.rate_limit_per_hour and path == "/api/chat" and method == "POST":
        ip = (request.headers.get("x-forwarded-for") or (request.client.host if request.client else "?")).split(",")[0]
        q, now = _hits[ip], time.time()
        while q and now - q[0] > 3600:
            q.popleft()
        if len(q) >= settings.rate_limit_per_hour:
            return JSONResponse({"detail": "Demo limit reached, please try again in an hour."}, 429)
        q.append(now)
    return await call_next(request)


class ChatIn(BaseModel):
    message: str = Field(min_length=1, max_length=2000)
    conversation_id: str | None = None
    page_url: str | None = None
    context: str | None = Field(default=None, max_length=500)  # e.g. product the visitor is viewing


class UrlIn(BaseModel):
    url: str


class TicketPatch(BaseModel):
    status: str = Field(pattern="^(open|in_progress|resolved)$")


# ---------------- pages ----------------
@app.get("/", include_in_schema=False)
def admin_page():
    return FileResponse(STATIC / "admin.html")


@app.get("/demo", include_in_schema=False)
def demo_page():
    return FileResponse(STATIC / "demo.html")


@app.get("/widget.js", include_in_schema=False)
def widget():
    return FileResponse(STATIC / "widget.js", media_type="application/javascript")


# ---------------- chat ----------------
@app.post("/api/chat")
async def chat(body: ChatIn):
    reply = await run_in_threadpool(
        state["agent"].chat, body.message, body.conversation_id, body.page_url, body.context)
    return reply.to_dict()


@app.get("/api/config")
def public_config():
    return {"company": settings.company_name, "assistant": settings.assistant_name, "read_only": settings.read_only}


# ---------------- knowledge base ----------------
@app.post("/api/documents")
async def upload(files: list[UploadFile] = File(...)):
    out = []
    for f in files:
        data = await f.read()
        try:
            out.append(await run_in_threadpool(
                ingest, f.filename, read_file(f.filename, data), "file", state["retriever"].embedder))
        except ValueError as e:
            raise HTTPException(422, str(e)) from e
    state["retriever"].refresh()
    return out


@app.post("/api/documents/url")
async def add_url(body: UrlIn):
    try:
        name, pages = await run_in_threadpool(fetch_url, body.url)
        doc = await run_in_threadpool(ingest, name, pages, "url", state["retriever"].embedder)
    except Exception as e:
        raise HTTPException(422, f"Could not ingest {body.url}: {e}") from e
    state["retriever"].refresh()
    return doc


@app.get("/api/documents")
def list_documents():
    return db.rows("SELECT * FROM documents ORDER BY created_at DESC")


@app.delete("/api/documents/{doc_id}")
def delete_document(doc_id: str):
    with db.tx() as c:
        c.execute("DELETE FROM documents WHERE id=?", (doc_id,))
    state["retriever"].refresh()
    return {"deleted": doc_id}


@app.get("/api/search")
def search(q: str):
    return [h.__dict__ for h in state["retriever"].search(q, k=5)]


# ---------------- conversations, leads, tickets ----------------
@app.get("/api/conversations")
def conversations():
    return db.rows(
        """SELECT c.id, c.created_at, c.status, c.page_url, COUNT(m.id) AS messages,
                  (SELECT content FROM messages WHERE conversation_id=c.id AND role='user' ORDER BY id LIMIT 1) AS first_question
           FROM conversations c LEFT JOIN messages m ON m.conversation_id=c.id
           GROUP BY c.id ORDER BY c.created_at DESC LIMIT 200"""
    )


@app.get("/api/conversations/{conv_id}")
def conversation(conv_id: str):
    msgs = db.rows("SELECT * FROM messages WHERE conversation_id=? ORDER BY id", (conv_id,))
    for m in msgs:
        m["sources"] = json.loads(m["sources"]) if m["sources"] else []
    return msgs


@app.get("/api/leads")
def leads():
    return db.rows("SELECT * FROM leads ORDER BY created_at DESC")


@app.get("/api/tickets")
def tickets():
    return db.rows("SELECT * FROM tickets ORDER BY CASE priority WHEN 'urgent' THEN 0 WHEN 'high' THEN 1 ELSE 2 END, created_at DESC")


@app.patch("/api/tickets/{ticket_id}")
def update_ticket(ticket_id: int, body: TicketPatch):
    with db.tx() as c:
        c.execute("UPDATE tickets SET status=? WHERE id=?", (body.status, ticket_id))
    return {"id": ticket_id, "status": body.status}


# ---------------- analytics ----------------
@app.get("/api/stats")
def stats():
    convs = db.rows("SELECT id, status, created_at FROM conversations")
    answers = db.rows("SELECT confidence, latency_ms, action, created_at FROM messages WHERE role='assistant'")
    questions = db.rows("SELECT content FROM messages WHERE role='user' ORDER BY id DESC LIMIT 300")
    total = len(convs)
    escalated = sum(1 for c in convs if c["status"] == "escalated")
    conf = [a["confidence"] for a in answers if a["confidence"] is not None]
    lat = [a["latency_ms"] for a in answers if a["latency_ms"]]

    today = datetime.now(timezone.utc).date()
    days = [(today - timedelta(days=i)).isoformat() for i in range(13, -1, -1)]
    per_day = Counter(c["created_at"][:10] for c in convs)

    words = Counter()
    stop = set("the a an is are i my to for of and on in it do does can what how with you your me be this that which there from have will about need want please get".split())
    for q in questions:
        words.update(w for w in q["content"].lower().replace("?", "").split() if len(w) > 3 and w not in stop)

    return {
        "conversations": total,
        "messages": len(answers),
        "resolution_rate": round(100 * (total - escalated) / total, 1) if total else 0,
        "escalations": escalated,
        "leads": db.rows("SELECT COUNT(*) AS n FROM leads")[0]["n"],
        "open_tickets": db.rows("SELECT COUNT(*) AS n FROM tickets WHERE status!='resolved'")[0]["n"],
        "avg_confidence": round(sum(conf) / len(conf), 2) if conf else 0,
        "avg_latency_ms": int(sum(lat) / len(lat)) if lat else 0,
        "documents": db.rows("SELECT COUNT(*) AS n FROM documents")[0]["n"],
        "chunks": db.rows("SELECT COUNT(*) AS n FROM chunks")[0]["n"],
        "daily": [{"day": d, "count": per_day.get(d, 0)} for d in days],
        "top_topics": [{"term": w, "count": n} for w, n in words.most_common(8)],
    }
