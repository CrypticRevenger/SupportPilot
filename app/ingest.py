"""Turn files and web pages into embedded chunks stored in SQLite."""
from __future__ import annotations

import io
import re
import uuid

import numpy as np

from . import db
from .config import settings


def read_file(name: str, data: bytes) -> list[tuple[str, int | None]]:
    """Return [(text, page_number)] for PDF, DOCX, Markdown/TXT or HTML."""
    lower = name.lower()
    if lower.endswith(".pdf"):
        from pypdf import PdfReader

        return [(p.extract_text() or "", i + 1) for i, p in enumerate(PdfReader(io.BytesIO(data)).pages)]
    if lower.endswith(".docx"):
        from docx import Document

        return [("\n".join(p.text for p in Document(io.BytesIO(data)).paragraphs), None)]
    text = data.decode("utf-8", errors="ignore")
    if lower.endswith((".html", ".htm")):
        text = html_to_text(text)
    return [(text, None)]


def html_to_text(html: str) -> str:
    from bs4 import BeautifulSoup

    soup = BeautifulSoup(html, "html.parser")
    for tag in soup(["script", "style", "nav", "footer", "header", "noscript", "svg"]):
        tag.decompose()
    return soup.get_text(" ", strip=True)


def fetch_url(url: str) -> tuple[str, list[tuple[str, int | None]]]:
    import requests
    from bs4 import BeautifulSoup

    resp = requests.get(url, timeout=20, headers={"User-Agent": "SupportPilot/1.0 (knowledge-base ingest)"})
    resp.raise_for_status()
    title = BeautifulSoup(resp.text, "html.parser").title
    name = (title.get_text(strip=True) if title else url)[:120]
    return name, [(html_to_text(resp.text), None)]


def chunk_text(text: str, size: int | None = None, overlap: int | None = None) -> list[str]:
    """Sentence-aware chunking with character overlap between neighbouring chunks."""
    size = size or settings.chunk_size
    overlap = settings.chunk_overlap if overlap is None else overlap
    text = re.sub(r"\s+", " ", text).strip()
    if not text:
        return []
    sentences = re.split(r"(?<=[.!?])\s+", text)
    chunks: list[str] = []
    current = ""
    for s in sentences:
        while len(s) > size:  # hard-split very long sentences
            head, s = s[:size], s[size:]
            if current:
                chunks.append(current)
                current = ""
            chunks.append(head)
        if len(current) + len(s) + 1 <= size:
            current = f"{current} {s}".strip()
        else:
            if current:
                chunks.append(current)
            tail = current[-overlap:] if overlap and current else ""
            current = f"{tail} {s}".strip()
    if current:
        chunks.append(current)
    return chunks


def ingest(name: str, pages: list[tuple[str, int | None]], source_type: str, embedder) -> dict:
    pieces = [(chunk, page) for text, page in pages for chunk in chunk_text(text)]
    if not pieces:
        raise ValueError(f"No readable text found in {name}")
    vectors = embedder.encode([p[0] for p in pieces], normalize_embeddings=True).astype(np.float32)
    doc_id = uuid.uuid4().hex[:10]
    with db.tx() as c:
        c.execute(
            "INSERT INTO documents (id, name, source_type, chunk_count, created_at) VALUES (?,?,?,?,?)",
            (doc_id, name, source_type, len(pieces), db.now()),
        )
        c.executemany(
            "INSERT INTO chunks (doc_id, text, page, embedding) VALUES (?,?,?,?)",
            [(doc_id, t, p, v.tobytes()) for (t, p), v in zip(pieces, vectors)],
        )
    return {"id": doc_id, "name": name, "chunks": len(pieces)}
