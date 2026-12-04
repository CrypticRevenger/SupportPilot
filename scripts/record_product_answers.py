"""Record the agent's answer to "Ask Leafy about this" for every demo product (used by the static replay site).

Needs a running server:  python scripts/record_product_answers.py http://localhost:8000
"""
import json
import sys
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parent.parent
API = (sys.argv[1] if len(sys.argv) > 1 else "http://localhost:8000").rstrip("/")
PRODUCTS = [  # name, kind, short description, price
    ("FrostFree 340L", "refrigerator, large appliance", "Inverter · convertible freezer", "₹32,990"),
    ("AquaWave 8kg", "washing machine, large appliance", "Front load · steam wash", "₹36,490"),
    ("CoolBreeze 1.5T", "split air conditioner, large appliance", "5-star split AC · Wi-Fi", "₹41,990"),
    ("BrewMate Kettle", "electric kettle, small appliance", "1.7L · auto shut-off", "₹1,499"),
    ("DuoCool 580L", "refrigerator, large appliance", "Side-by-side · app control", "₹74,990"),
    ("AquaWave 7kg", "washing machine, large appliance", "Top load · 15-min quick wash", "₹19,990"),
    ("CoolBreeze 1T", "split air conditioner, large appliance", "3-star split AC", "₹31,490"),
    ("MixPro 750W", "mixer grinder, small appliance", "3 jars · overload guard", "₹3,299"),
]
out = []
for name, kind, desc, price in PRODUCTS:
    context = f"{name} — {kind} ({desc}, {price})"
    q = f"Tell me about the {name}: key features, warranty and delivery time."
    r = requests.post(f"{API}/api/chat", json={"message": q, "context": context}, timeout=300).json()
    out.append({"q": q, "product": name, "answer": r["answer"], "action": r["action"],
                "sources": r["sources"], "suggestions": r["suggestions"]})
    print(r["action"], name, "|", r["answer"][:70].replace("\n", " "))
(ROOT / "demo" / "product_answers.json").write_text(json.dumps(out, indent=1, ensure_ascii=False), encoding="utf-8")
