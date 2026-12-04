"""Record realistic demo conversations with the real agent and save them as demo/demo_data.json.

Run once with a working LLM backend. A hosted demo then loads the file (DEMO_DATA=true) so the
dashboard shows real conversations, leads and tickets without spending API calls on start-up.

    DB_PATH=data/demo_build.db python scripts/build_demo_data.py
"""
import json
import os
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.environ["DB_PATH"] = str((ROOT / os.environ.get("DB_PATH", "data/demo_build.db")).resolve())

from app import db  # noqa: E402
from app.agent import SupportAgent  # noqa: E402
from app.retrieval import HybridRetriever  # noqa: E402

# (days ago, page context, [visitor messages])
SCRIPT = [
    (13, None, ["Is my washing machine motor covered and for how long?", "How do I register it?"]),
    (12, None, ["What's your return policy if my fridge arrives damaged?"]),
    (11, None, ["How much is express delivery and which cities get it?"]),
    (10, "CoolBreeze 1.5T, split air conditioner, large appliance (5-star split AC, Wi-Fi, Rs 41,990)",
     ["Will this cool a 170 sq ft bedroom?", "Does installation cost extra?"]),
    (9, None, ["My AC is sparking and there is a burning smell!"]),
    (8, None, ["We're opening a 40-room hotel and need ACs and fridges for every room. What bulk pricing do you offer?",
               "I'm Priya Nair from Coastline Stays, priya@coastline-stays.example"]),
    (7, None, ["Which washing machine is best for allergies?"]),
    (6, "MixPro 750W, mixer grinder, small appliance (3 jars, overload guard, Rs 3,299)",
     ["Tell me about the MixPro 750W: key features, warranty and delivery time."]),
    (5, None, ["Do you sell dishwashers?", "Yes please, connect me with the team"]),
    (4, None, ["Can I get store credit instead of a refund?"]),
    (3, None, ["Our office needs 25 kettles and 10 mixers for the pantry. Can I get a quote?",
               "Arjun Rao, Finlytics, arjun@finlytics.example, +91 98000 11111"]),
    (2, None, ["Is the AquaWave 7kg good for a family of four?"]),
    (1, None, ["My fridge is making a loud buzzing noise since yesterday, it's under warranty"]),
    (0, None, ["What are your support hours?"]),
]


def main() -> None:
    db_file = Path(os.environ["DB_PATH"])
    db_file.unlink(missing_ok=True)
    db.init_db()
    import subprocess
    subprocess.run([sys.executable, str(ROOT / "scripts" / "seed.py")], check=True, env=os.environ.copy())
    chunks = db.rows("SELECT COUNT(*) AS n FROM chunks")[0]["n"]
    if not chunks:
        raise SystemExit("Knowledge base is empty after seeding; refusing to record answers without sources.")
    print(f"Knowledge base ready: {chunks} chunks")
    agent = SupportAgent(HybridRetriever())

    out = {"conversations": [], "leads": [], "tickets": []}
    for days_ago, context, turns in SCRIPT:
        conv = None
        for msg in turns:
            reply = agent.chat(msg, conv, "https://brightleaf.example/demo", context)
            conv = reply.conversation_id
            print(f"[{reply.action}] {msg[:60]}")
        status = db.rows("SELECT status FROM conversations WHERE id=?", (conv,))[0]["status"]
        msgs = db.rows("SELECT role, content, sources, confidence, action, latency_ms FROM messages "
                       "WHERE conversation_id=? ORDER BY id", (conv,))
        out["conversations"].append({"id": conv, "days_ago": days_ago, "status": status, "messages": msgs})
        out["leads"] += [dict(r, days_ago=days_ago) for r in db.rows(
            "SELECT conversation_id, name, email, phone, interest FROM leads WHERE conversation_id=?", (conv,))]
        out["tickets"] += [dict(r, days_ago=days_ago) for r in db.rows(
            "SELECT conversation_id, summary, priority, status FROM tickets WHERE conversation_id=?", (conv,))]

    dest = ROOT / "demo" / "demo_data.json"
    dest.parent.mkdir(exist_ok=True)
    out["generated_at"] = datetime.now().isoformat(timespec="seconds")
    dest.write_text(json.dumps(out, indent=1, ensure_ascii=False), encoding="utf-8")
    print(f"Saved {len(out['conversations'])} conversations, {len(out['leads'])} leads, "
          f"{len(out['tickets'])} tickets -> {dest}")


if __name__ == "__main__":
    main()
