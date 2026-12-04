"""LLM backends behind one function. Switch with LLM_BACKEND."""
from __future__ import annotations

import shutil
import subprocess
import tempfile

import requests

from .config import settings


class LLMError(RuntimeError):
    pass


def complete(system: str, user: str) -> str:
    backend = settings.llm_backend
    if backend == "anthropic":
        if not settings.anthropic_api_key:
            raise LLMError("ANTHROPIC_API_KEY is not set")
        r = requests.post(
            "https://api.anthropic.com/v1/messages",
            headers={
                "x-api-key": settings.anthropic_api_key,
                "anthropic-version": "2023-06-01",
                "content-type": "application/json",
            },
            json={
                "model": settings.llm_model or "claude-sonnet-5-5",
                "max_tokens": 900,
                "system": system,
                "messages": [{"role": "user", "content": user}],
            },
            timeout=90,
        )
        if r.status_code >= 400:
            raise LLMError(f"Anthropic API {r.status_code}: {r.text[:200]}")
        return "".join(b.get("text", "") for b in r.json()["content"])

    if backend == "openai":
        if not settings.openai_api_key:
            raise LLMError("OPENAI_API_KEY is not set")
        r = requests.post(
            f"{settings.openai_base_url}/chat/completions",
            headers={"Authorization": f"Bearer {settings.openai_api_key}"},
            json={
                "model": settings.llm_model or "gpt-4o-mini",
                "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
                "response_format": {"type": "json_object"},
                "temperature": 0.2,
            },
            timeout=90,
        )
        if r.status_code >= 400:
            raise LLMError(f"OpenAI-compatible API {r.status_code}: {r.text[:200]}")
        return r.json()["choices"][0]["message"]["content"]

    if backend == "claude_cli":
        exe = shutil.which("claude")
        if not exe:
            raise LLMError("Claude Code CLI not found on PATH")
        args = [exe, "-p", "--output-format", "text"]
        if settings.llm_model:
            args += ["--model", settings.llm_model]
        # Run outside the project so no local CLAUDE.md or settings leak into the prompt.
        with tempfile.TemporaryDirectory() as tmp:
            out = subprocess.run(
                args, input=f"{system}\n\n{user}", capture_output=True, text=True,
                encoding="utf-8", timeout=180, cwd=tmp,
            )
        if out.returncode != 0:
            raise LLMError(out.stderr.strip()[:300] or "Claude Code returned an error")
        return out.stdout

    raise LLMError(f"Unknown LLM_BACKEND '{backend}'")
