<div align="center">

# 🍃 SupportPilot

[![tests](https://github.com/CrypticRevenger/SupportPilot/actions/workflows/tests.yml/badge.svg)](https://github.com/CrypticRevenger/SupportPilot/actions/workflows/tests.yml)

**An AI customer-support agent you add to any website with one line of code.**
It answers from your own documents with citations, captures sales leads, and hands
urgent or unresolved issues to a human, with a dashboard to see all of it.

[**Live demo →**](https://crypticrevenger.github.io/SupportPilot/) · [Dashboard](https://crypticrevenger.github.io/SupportPilot/dashboard.html) · [How it works](#how-it-works) · [Run it locally](#run-it-locally) · [Results](#retrieval-quality)

![Demo store with the SupportPilot widget](docs/screenshots/demo-store.jpg)

</div>

---

## What it does

| | |
|---|---|
| 💬 **Answers from your documents** | Upload PDFs, Word files or web pages. Every answer cites the exact document and page it came from. |
| 🛍️ **Knows what the visitor is looking at** | The site can tell the assistant which product, order or plan is on screen, so "does *this* have a warranty?" just works. |
| 🎯 **Captures leads** | Spots buying intent (bulk orders, quotes, demos), politely asks for name and email, and saves the lead. |
| 🚨 **Escalates to a human** | Safety issues are flagged **urgent** with instructions to unplug immediately; complaints and "talk to a person" requests become tickets. |
| 🙅 **Says "I don't know"** | If the answer isn't in the documents it says so and offers the team, instead of making things up. |
| 📊 **Admin dashboard** | Conversations with sources and confidence, leads, tickets, top topics, resolution rate, a retrieval tester and the install snippet. |
| 🔌 **One-line install** | A 12 KB dependency-free widget, themeable with two colours. |

```html
<script src="https://your-server/widget.js" defer
  data-title="Leafy · Brightleaf Help"
  data-color="#e2572b" data-color2="#1f4d3a"
  data-starters="Track my order|Return policy|Talk to sales"></script>
```

<table>
<tr>
<td><img src="docs/screenshots/chat-answer.png" alt="Cited answer in the chat widget"></td>
<td><img src="docs/screenshots/dashboard.png" alt="Admin dashboard"></td>
</tr>
<tr>
<td align="center"><sub>Cited answers about the product on screen</sub></td>
<td align="center"><sub>Admin dashboard</sub></td>
</tr>
</table>

## How it works

```
 visitor ──► widget.js ──► POST /api/chat
                               │
        ┌──────────────────────┴──────────────────────┐
        │ 1. Hybrid retrieval                          │
        │    BM25 (keywords) + MiniLM embeddings       │
        │    → Reciprocal Rank Fusion                  │
        │    → cross-encoder re-ranking → confidence   │
        │ 2. LLM reasoning (Claude / GPT / Llama …)    │
        │    grounded prompt + page context + history │
        │    → strict JSON: answer, citations, action  │
        │ 3. Actions, checked in code                  │
        │    capture_lead (valid email required)       │
        │    escalate (only real hand-off reasons)     │
        └──────────────────────┬──────────────────────┘
                               ▼
                 SQLite: conversations, leads, tickets → dashboard
```

- **Why hybrid search?** Embeddings understand meaning ("my fridge is noisy"), BM25 nails exact terms (model names like *CoolBreeze 1.5T*, prices). Fusing both, then re-ranking with a cross-encoder, beats either one alone.
- **Guardrails live in code, not just the prompt.** Leads are saved only with a valid email; tickets are opened only for safety issues, complaints or explicit requests for a person.
- **Swappable LLM.** Anthropic, OpenAI or any OpenAI-compatible API (Groq, Gemini, OpenRouter, Ollama) via one environment variable.

## Retrieval quality

Measured with `python eval/evaluate.py` on 12 hand-written questions over the sample knowledge base:

| Metric | Score |
|---|---|
| Hit@1 (right document ranked first) | **83 %** |
| Hit@3 | **100 %** |
| MRR | **0.90** |

## Run it locally

```bash
git clone https://github.com/CrypticRevenger/SupportPilot && cd SupportPilot
python -m venv .venv && source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env                                     # add an API key (see below)
python scripts/seed.py                                   # index the sample documents
uvicorn app.main:app --port 8000
```

Open **http://localhost:8000/demo** for the store with the widget, and **http://localhost:8000** for the dashboard.

**Choosing a model** (in `.env`):

| Provider | Settings |
|---|---|
| Anthropic | `LLM_BACKEND=anthropic` `ANTHROPIC_API_KEY=…` |
| OpenAI | `LLM_BACKEND=openai` `OPENAI_API_KEY=…` |
| Groq (free tier) | `LLM_BACKEND=openai` `OPENAI_BASE_URL=https://api.groq.com/openai/v1` `OPENAI_API_KEY=…` `LLM_MODEL=llama-3.3-70b-versatile` |

### Docker

```bash
docker build -t supportpilot .
docker run -p 8000:8000 --env-file .env supportpilot
```

### Public demo settings

`READ_ONLY=true` makes the dashboard view-only, `RATE_LIMIT_PER_HOUR=20` caps questions per visitor, and `DEMO_DATA=true` preloads recorded conversations from `demo/demo_data.json`.

## Live demo

**[crypticrevenger.github.io/SupportPilot](https://crypticrevenger.github.io/SupportPilot/)** is a static preview on GitHub Pages:
the store, the widget and the admin dashboard, running with **answers recorded from the real agent**
(`scripts/build_demo_data.py`, `scripts/record_product_answers.py`) so it works without a server or API key.
Every product's "Ask Leafy about this" button has its own recorded answer. For live answers to any question, run it locally or with Docker.
The store and brand are **fictional**.

Rebuild the static site with `python scripts/build_static_site.py http://localhost:8001` against a server started with `DEMO_DATA=true`, then push: the Pages workflow redeploys `site/` automatically.

## Project layout

```
app/
  main.py        FastAPI routes: chat, documents, conversations, leads, tickets, stats
  agent.py       prompt, page context, JSON parsing, lead / escalation guardrails
  retrieval.py   BM25 + embeddings + RRF + cross-encoder
  ingest.py      PDF / DOCX / HTML / URL parsing and sentence-aware chunking
  llm.py         Anthropic, OpenAI-compatible and Claude Code backends
  db.py          SQLite schema and helpers
static/          widget.js, demo store, admin dashboard (no build step)
eval/            retrieval benchmark
tests/           unit tests (pytest)
```

## Tests

```bash
pytest -q
```

---

Built by **Spandan Tripathy**. I build AI chatbots, RAG systems and automation for businesses. [Hire me on Fiverr](https://www.fiverr.com/spandantripathy).
