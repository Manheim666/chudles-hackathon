"""Thin async wrapper over Ollama's /api/chat.

Why `format`: Ollama can constrain generation to a JSON schema (grammar-based
decoding), so the model *cannot* produce invalid JSON or a department name
that is not in the enum. We still validate, because a timeout or an old
Ollama build can return something else.
"""
import json
from typing import Any

import httpx

from ..config import settings


class AIUnavailable(Exception):
    """Ollama is down, timed out, or returned something unusable."""


async def chat(
    messages: list[dict[str, Any]],
    *,
    schema: dict | None = None,
    temperature: float = 0.1,
    model: str | None = None,
    num_predict: int | None = None,
    timeout: float | None = None,
) -> str:
    payload: dict[str, Any] = {
        "model": model or settings.model_name,
        "messages": messages,
        "stream": False,
        # Thinking models (gemma4) otherwise spend num_predict on reasoning and return empty content.
        "think": False,
        "options": {"temperature": temperature},
    }
    if schema is not None:
        payload["format"] = schema
    if num_predict:
        payload["options"]["num_predict"] = num_predict
    try:
        async with httpx.AsyncClient(timeout=timeout or settings.ollama_timeout) as client:
            r = await client.post(f"{settings.ollama_url}/api/chat", json=payload)
    except httpx.TimeoutException as e:
        raise AIUnavailable("Model vaxtında cavab vermədi") from e
    except httpx.HTTPError as e:
        raise AIUnavailable("Ollama serverinə qoşulmaq olmur") from e
    if r.status_code != 200:
        raise AIUnavailable(f"Ollama xətası {r.status_code}: {r.text[:200]}")
    try:
        return r.json()["message"]["content"]
    except (ValueError, KeyError) as e:
        raise AIUnavailable("Ollama gözlənilməz cavab qaytardı") from e


async def chat_json(messages: list[dict[str, Any]], schema: dict, **kw) -> dict:
    content = await chat(messages, schema=schema, **kw)
    try:
        data = json.loads(content)
    except json.JSONDecodeError as e:
        raise AIUnavailable("Model etibarsız JSON qaytardı") from e
    if not isinstance(data, dict):
        raise AIUnavailable("Model JSON obyekt qaytarmadı")
    return data


async def health() -> dict:
    """Is Ollama up, and is the configured model pulled?"""
    try:
        async with httpx.AsyncClient(timeout=3) as client:
            r = await client.get(f"{settings.ollama_url}/api/tags")
        names = [m.get("name", "") for m in r.json().get("models", [])]
    except Exception:
        return {"ollama": False, "model": settings.model_name, "model_available": False}
    want = settings.model_name
    available = any(n == want or n.split(":")[0] == want or n == f"{want}:latest" for n in names)
    return {"ollama": True, "model": want, "model_available": available, "installed": names}
