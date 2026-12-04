"""Retrieval evaluation: does the right document land in the top-k for each test question?

Run:  python eval/evaluate.py          (retrieval only, free and fast)
      python eval/evaluate.py --answers (also asks the LLM and checks expected facts in the answer)
"""
import json
import sys
import time
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")  # Windows consoles default to cp1252
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app import db  # noqa: E402
from app.retrieval import HybridRetriever  # noqa: E402

cases = [json.loads(line) for line in (ROOT / "eval" / "qa.jsonl").read_text(encoding="utf-8").splitlines() if line.strip()]
db.init_db()
retriever = HybridRetriever()
check_answers = "--answers" in sys.argv
agent = None
if check_answers:
    from app.agent import SupportAgent

    agent = SupportAgent(retriever)

hit1 = hit3 = mrr = facts_ok = 0
for c in cases:
    hits = retriever.search(c["question"], k=3)
    docs = [h.doc_name for h in hits]
    rank = next((i for i, d in enumerate(docs) if c["doc"] in d), None)
    hit1 += rank == 0
    hit3 += rank is not None
    mrr += 1 / (rank + 1) if rank is not None else 0
    line = f"{'✓' if rank is not None else '✗'} {c['question'][:60]:<60} -> {docs[0] if docs else '-'}"
    if agent:
        t = time.perf_counter()
        ans = agent.chat(c["question"]).answer.lower()
        ok = all(f.lower() in ans for f in c.get("facts", []))
        facts_ok += ok
        line += f" | facts {'✓' if ok else '✗'} ({time.perf_counter() - t:.1f}s)"
    print(line)

n = len(cases)
print(f"\nRetrieval  hit@1 {hit1/n:.0%} · hit@3 {hit3/n:.0%} · MRR {mrr/n:.2f}  ({n} questions)")
if agent:
    print(f"Answers    contain expected facts: {facts_ok/n:.0%}")
