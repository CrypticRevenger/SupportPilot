"""Load every file in sample_docs/ into the knowledge base (skips files already ingested)."""
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from sentence_transformers import SentenceTransformer  # noqa: E402

from app import db  # noqa: E402
from app.config import settings  # noqa: E402
from app.ingest import ingest, read_file  # noqa: E402

db.init_db()
existing = {r["name"] for r in db.rows("SELECT name FROM documents")}
embedder = SentenceTransformer(settings.embed_model)
for f in sorted((ROOT / "sample_docs").glob("*")):
    if f.suffix.lower() not in {".pdf", ".docx", ".txt", ".md", ".html"} or f.name in existing:
        continue
    print(ingest(f.name, read_file(f.name, f.read_bytes()), "file", embedder))

# Hosted demo: preload recorded conversations so the dashboard isn't empty (DEMO_DATA=true).
demo_file = ROOT / "demo" / "demo_data.json"
if os.getenv("DEMO_DATA", "false").lower() == "true" and demo_file.exists() \
        and not db.rows("SELECT 1 FROM conversations LIMIT 1"):
    import json
    import random
    from datetime import datetime, timedelta, timezone

    data = json.loads(demo_file.read_text(encoding="utf-8"))
    rnd = random.Random(7)
    base = datetime.now(timezone.utc).replace(microsecond=0)

    def at(days_ago: int, minutes: int = 0) -> str:
        t = base - timedelta(days=days_ago, hours=rnd.randint(0, 6)) + timedelta(minutes=minutes)
        return min(t, base).isoformat()

    with db.tx() as c:
        for conv in data["conversations"]:
            start = at(conv["days_ago"])
            c.execute("INSERT INTO conversations (id, created_at, page_url, status) VALUES (?,?,?,?)",
                      (conv["id"], start, "https://brightleaf.example/demo", conv["status"]))
            for i, m in enumerate(conv["messages"]):
                c.execute("INSERT INTO messages (conversation_id, role, content, sources, confidence, action, latency_ms,"
                          " created_at) VALUES (?,?,?,?,?,?,?,?)",
                          (conv["id"], m["role"], m["content"], m["sources"], m["confidence"], m["action"],
                           m["latency_ms"], start))
        for l in data["leads"]:
            c.execute("INSERT INTO leads (conversation_id, name, email, phone, interest, created_at) VALUES (?,?,?,?,?,?)",
                      (l["conversation_id"], l["name"], l["email"], l["phone"], l["interest"], at(l["days_ago"])))
        for t in data["tickets"]:
            c.execute("INSERT INTO tickets (conversation_id, summary, priority, status, created_at) VALUES (?,?,?,?,?)",
                      (t["conversation_id"], t["summary"], t["priority"], t["status"], at(t["days_ago"])))
    print(f"Loaded demo data: {len(data['conversations'])} conversations")
