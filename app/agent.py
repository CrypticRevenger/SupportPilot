"""The support agent: retrieve -> reason -> act (answer, capture a lead, or escalate to a human)."""
from __future__ import annotations

import json
import re
import time
from dataclasses import asdict, dataclass, field

from . import db
from .config import settings
from .llm import LLMError, complete
from .retrieval import Hit, HybridRetriever

ACTIONS = {"none", "capture_lead", "escalate"}
EMAIL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+")
# A ticket is only opened when the visitor actually wants a person, reports a problem, or it is a safety issue.
WANTS_HUMAN = re.compile(
    r"\b(human|agent|person|someone|call ?back|callback|contact me|complain\w*|not working|broken|damaged|"
    r"refund|yes|yeah|sure|please do|connect me)\b", re.I)


def system_prompt() -> str:
    return f"""You are {settings.assistant_name}, the AI support assistant for {settings.company_name}.
Tone: {settings.tone}. Keep answers under 120 words; use short bullet points for lists.

RULES
0. Greetings and small talk ("hi", "how are you", "thanks"): reply warmly in one or two sentences, say what you can
   help with, action "none", no citations.
1. Answer ONLY from the KNOWLEDGE passages. Cite them inline as [1], [2]. Never invent policies, prices or dates.
   Answer only the current question. Never comment on, correct or apologise for your earlier answers unless the
   visitor explicitly asks about them.
2. If the knowledge does not contain a detail, say so briefly and OFFER to connect them with the team
   (action "none"). Do not create a ticket just because a detail is missing.
3. Safety issues (sparks, smoke, burning smell, gas leak, electric shock): tell them to switch off and unplug
   immediately, then action "escalate" with priority "urgent".
4. Action "escalate" only when the visitor asks for a human/callback, accepts your offer to connect them, or reports
   a complaint or problem you cannot resolve.
5. Sales intent (bulk order, quote, demo, product recommendation for purchase, wants to be contacted):
   politely ask for name and email (phone optional). Once BOTH name and email are known from the conversation,
   use action "capture_lead" and fill the lead fields. Do not ask again for details already given.
6. Offer 2-3 short follow-up suggestions the visitor might click.

Reply with ONLY a JSON object, no markdown fences:
{{"answer": str, "citations": [int], "action": "none"|"capture_lead"|"escalate",
  "lead": {{"name": str, "email": str, "phone": str|null, "interest": str}} | null,
  "ticket": {{"summary": str, "priority": "normal"|"high"|"urgent"}} | null,
  "suggestions": [str]}}"""


def retrieval_query(message: str, past: list[dict], context: str | None) -> str:
    """Build the search query. Page context (e.g. the product being viewed) always wins;
    the previous user turn is only added for short follow-ups like 'and the price?'."""
    if context:
        return f"{context} {message}"
    last_user = next((m["content"] for m in reversed(past) if m["role"] == "user"), "")
    if last_user and len(message.split()) <= 6:
        return f"{last_user} {message}"
    return message


def user_prompt(question: str, hits: list[Hit], past: list[dict], confidence: float, context: str | None = None) -> str:
    knowledge = "\n\n".join(
        f"[{n}] {h.doc_name}{f' (page {h.page})' if h.page else ''}:\n{h.text}" for n, h in enumerate(hits, 1)
    ) or "(no relevant passages found)"
    convo = "\n".join(f"{m['role'].upper()}: {m['content']}" for m in past) or "(start of conversation)"
    level = "HIGH" if confidence >= 0.6 else "MEDIUM" if confidence >= settings.min_confidence else "LOW"
    page = (
        f"PAGE CONTEXT: the visitor is currently looking at -> {context}. "
        "Words like 'this', 'it' or 'this product' refer to THIS item, not to items discussed earlier.\n\n"
        if context else ""
    )
    return (
        f"KNOWLEDGE (retrieval confidence {confidence:.2f}, {level}):\n{knowledge}\n\n"
        f"CONVERSATION SO FAR:\n{convo}\n\n{page}VISITOR: {question}"
    )


def parse_reply(raw: str) -> dict:
    """Extract the JSON object from the model output; degrade gracefully to plain text."""
    start, end = raw.find("{"), raw.rfind("}")
    if start != -1 and end > start:
        try:
            data = json.loads(raw[start : end + 1])
            if isinstance(data, dict) and isinstance(data.get("answer"), str):
                return data
        except json.JSONDecodeError:
            pass
    return {"answer": raw.strip(), "citations": [], "action": "none", "suggestions": []}


@dataclass
class Reply:
    conversation_id: str
    answer: str
    action: str
    confidence: float
    sources: list[dict] = field(default_factory=list)
    suggestions: list[str] = field(default_factory=list)
    lead_id: int | None = None
    ticket_id: int | None = None
    latency_ms: int = 0

    def to_dict(self) -> dict:
        return asdict(self)


class SupportAgent:
    def __init__(self, retriever: HybridRetriever):
        self.retriever = retriever

    def chat(self, message: str, conversation_id: str | None = None, page_url: str | None = None,
             context: str | None = None) -> Reply:
        t0 = time.perf_counter()
        conv = db.ensure_conversation(conversation_id, page_url)
        past = db.history(conv)
        db.add_message(conv, "user", message)

        hits = self.retriever.search(retrieval_query(message, past, context))
        if context:
            # Also search the bare question so general policies (delivery, returns) are found
            # alongside the product details.
            seen = {h.chunk_id for h in hits}
            hits += [h for h in self.retriever.search(message, k=6) if h.chunk_id not in seen][:3]
        confidence = hits[0].score if hits else 0.0

        try:
            data = parse_reply(complete(system_prompt(), user_prompt(message, hits, past, confidence, context)))
        except LLMError as e:
            data = {
                "answer": "Sorry, I'm having trouble right now. I've passed your question to our team.",
                "action": "escalate", "ticket": {"summary": f"LLM failure: {e}. Question: {message}", "priority": "high"},
            }

        action = data.get("action") if data.get("action") in ACTIONS else "none"
        lead_id = ticket_id = None
        if action == "capture_lead":
            lead = data.get("lead") or {}
            if lead.get("email") and EMAIL.fullmatch(lead["email"].strip()):
                lead_id = db.add_lead(conv, lead)
            else:
                action = "none"  # model wanted a lead but the email is missing/invalid: keep chatting
        elif action == "escalate":
            t = data.get("ticket") or {}
            prio = t.get("priority") if t.get("priority") in {"normal", "high", "urgent"} else "normal"
            if prio == "normal" and not WANTS_HUMAN.search(message):
                action = "none"  # missing info alone is not a reason to open a ticket
        if action == "escalate":
            ticket_id = db.add_ticket(conv, t.get("summary") or message, prio)

        cited = {int(c) for c in data.get("citations", []) if str(c).isdigit()}
        sources = [
            {"n": n, "doc": h.doc_name, "page": h.page, "score": h.score, "snippet": h.text[:280], "cited": n in cited}
            for n, h in enumerate(hits, 1)
        ]
        latency = int((time.perf_counter() - t0) * 1000)
        db.add_message(conv, "assistant", data["answer"], sources, confidence, action, latency)
        return Reply(conv, data["answer"], action, round(confidence, 3), sources,
                     [s for s in data.get("suggestions", []) if isinstance(s, str)][:3], lead_id, ticket_id, latency)
