"""Build a static, server-free preview of SupportPilot for GitHub Pages (output: site/).

The store and widget run in *replay* mode: answers come from conversations recorded with the
real agent (demo/demo_data.json + demo/product_answers.json). The dashboard reads JSON snapshots
exported from a running demo server.

    python scripts/build_static_site.py http://localhost:8001   # a server started with DEMO_DATA / demo.db
"""
import json
import shutil
import sys
from pathlib import Path
from urllib.parse import quote

import requests

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "site"
API = (sys.argv[1] if len(sys.argv) > 1 else "http://localhost:8001").rstrip("/")
REPO = "https://github.com/CrypticRevenger/SupportPilot"

STARTERS = ("What's your return policy if my fridge arrives damaged?|Is my washing machine motor covered?"
            "|Bulk pricing for a 40-room hotel")


def get(path: str):
    r = requests.get(API + path, timeout=60)
    r.raise_for_status()
    return r.json()


def write_json(rel: str, data) -> None:
    f = OUT / rel
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")


def replay_items() -> list[dict]:
    items = []
    demo = json.loads((ROOT / "demo" / "demo_data.json").read_text(encoding="utf-8"))
    for conv in demo["conversations"]:
        msgs = conv["messages"]
        for user, bot in zip(msgs, msgs[1:]):
            if user["role"] != "user" or bot["role"] != "assistant":
                continue
            items.append({"q": user["content"], "answer": bot["content"], "action": bot["action"],
                          "sources": json.loads(bot["sources"]) if bot["sources"] else []})
    products = ROOT / "demo" / "product_answers.json"
    if products.exists():
        items += json.loads(products.read_text(encoding="utf-8"))
    return items


def main() -> None:
    shutil.rmtree(OUT, ignore_errors=True)
    OUT.mkdir()
    static = ROOT / "static"

    # 1. Store front + widget in replay mode
    demo = (static / "demo.html").read_text(encoding="utf-8")
    demo = demo.replace('<script src="/widget.js" defer', '<script src="widget.js" defer data-replay="replay.json"')
    demo = demo.replace('data-starters="What\'s your return policy?|Is my washing machine motor covered?|I need 60 ACs for my hotel"',
                        f'data-starters="{STARTERS}"')
    demo = demo.replace(
        "Chat with the assistant at the bottom right →</div>",
        'Static preview with recorded AI answers · <a href="dashboard.html" style="color:var(--amber)">see the admin dashboard</a>'
        f' · <a href="{REPO}" style="color:var(--amber)">source code</a></div>')
    (OUT / "index.html").write_text(demo, encoding="utf-8")
    shutil.copy(static / "widget.js", OUT / "widget.js")
    write_json("replay.json", {"items": replay_items()})

    # 2. Dashboard reading JSON snapshots
    admin = (static / "admin.html").read_text(encoding="utf-8")
    admin = admin.replace(
        "const api = (p, o) => fetch(p, o)",
        "const api = (p, o) => (o && o.method && o.method !== 'GET') ? Promise.reject(new Error('This static preview is read-only.'))"
        " : (p.startsWith('/api/search') ? Promise.reject(new Error('The retrieval tester needs the live server. Run it locally (see README).'))"
        " : fetch('api/' + p.replace(/^\\/api\\//, '').split('?')[0] + '.json'))")
    admin = admin.replace('<a href="/demo" target="_blank">Open demo site ↗</a>', '<a href="index.html">Open demo site ↗</a>')
    (OUT / "dashboard.html").write_text(admin, encoding="utf-8")
    for name in ["config", "stats", "documents", "conversations", "leads", "tickets"]:
        write_json(f"api/{name}.json", get(f"/api/{name}"))
    for conv in get("/api/conversations"):
        write_json(f"api/conversations/{conv['id']}.json", get(f"/api/conversations/{quote(conv['id'])}"))
    (OUT / ".nojekyll").write_text("")
    print(f"Built {OUT} with {len(replay_items())} recorded answers")


if __name__ == "__main__":
    main()
