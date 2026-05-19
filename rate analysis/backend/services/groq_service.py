"""Call Groq chat completions (API key from environment; never send key to browser)."""

from __future__ import annotations

import json
import os
import urllib.error
import urllib.request

GROQ_URL = "https://api.groq.com/openai/v1/chat/completions"


def groq_chat(
    system: str,
    user: str,
    model: str | None = None,
) -> str:
    key = os.environ.get("GROQ_API_KEY", "").strip()
    if not key:
        return (
            "GROQ_API_KEY is not set. Add it to your environment before starting Flask, e.g.\n"
            "  Windows (PowerShell): $env:GROQ_API_KEY = 'gsk_...'\n"
            "  then: python app.py"
        )

    m = model or os.environ.get("GROQ_MODEL", "llama-3.3-70b-versatile")
    body = json.dumps(
        {
            "model": m,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
            "temperature": 0.4,
            "max_tokens": 1200,
        }
    ).encode("utf-8")

    req = urllib.request.Request(
        GROQ_URL,
        data=body,
        method="POST",
        headers={
            "Authorization": f"Bearer {key}",
            "Content-Type": "application/json",
            "Accept": "application/json",
            "User-Agent": "rate-analysis-backend/1.0 (+python-urllib)",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=60) as resp:
            data = json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        err_body = e.read().decode("utf-8", errors="replace")
        return f"Groq API error ({e.code}): {err_body[:500]}"
    except Exception as e:
        return f"Groq request failed: {e!s}"

    try:
        return data["choices"][0]["message"]["content"].strip()
    except (KeyError, IndexError, TypeError):
        return json.dumps(data)[:2000]
