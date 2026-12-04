"""Runtime settings, read from environment variables (see .env.example)."""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def _bool(name: str, default: bool) -> bool:
    return os.getenv(name, str(default)).lower() in {"1", "true", "yes", "on"}


@dataclass
class Settings:
    # LLM: "anthropic", "openai" or "claude_cli" (local Claude Code, handy for demos)
    llm_backend: str = os.getenv("LLM_BACKEND", "anthropic")
    llm_model: str = os.getenv("LLM_MODEL", "")
    anthropic_api_key: str = os.getenv("ANTHROPIC_API_KEY", "")
    openai_api_key: str = os.getenv("OPENAI_API_KEY", "")
    # Any OpenAI-compatible API: Groq (https://api.groq.com/openai/v1), Gemini, OpenRouter, Together, Ollama...
    openai_base_url: str = os.getenv("OPENAI_BASE_URL", "https://api.openai.com/v1").rstrip("/")
    # Public demos: cap questions per visitor per hour to protect the free API quota (0 = off)
    rate_limit_per_hour: int = int(os.getenv("RATE_LIMIT_PER_HOUR", "0"))
    # Public demos: dashboard can be viewed but not changed (no uploads/deletes)
    read_only: bool = os.getenv("READ_ONLY", "false").lower() == "true"

    # Retrieval
    embed_model: str = os.getenv("EMBED_MODEL", "all-MiniLM-L6-v2")
    rerank_model: str = os.getenv("RERANK_MODEL", "cross-encoder/ms-marco-MiniLM-L-6-v2")
    use_reranker: bool = _bool("USE_RERANKER", True)
    chunk_size: int = int(os.getenv("CHUNK_SIZE", "700"))
    chunk_overlap: int = int(os.getenv("CHUNK_OVERLAP", "120"))
    top_k: int = int(os.getenv("TOP_K", "4"))
    # Below this confidence the agent must not guess; it offers a human hand-off instead.
    min_confidence: float = float(os.getenv("MIN_CONFIDENCE", "0.35"))

    # Business profile used in the system prompt
    company_name: str = os.getenv("COMPANY_NAME", "Brightleaf Home Appliances")
    assistant_name: str = os.getenv("ASSISTANT_NAME", "Leafy")
    tone: str = os.getenv("TONE", "friendly, concise and professional")

    db_path: Path = field(default_factory=lambda: Path(os.getenv("DB_PATH", str(ROOT / "data" / "supportpilot.db"))))
    cors_origins: list[str] = field(default_factory=lambda: os.getenv("CORS_ORIGINS", "*").split(","))


settings = Settings()
