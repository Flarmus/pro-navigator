"""Клиент LLM через OpenRouter с цепочкой бесплатных моделей, кэшем и офлайн-режимом.

Если ключа нет, лимит исчерпан или все модели недоступны, ``complete_json`` возвращает ``None`` —
вызывающий код использует детерминированный шаблон. Сервис никогда не падает из-за LLM.
"""

import hashlib
import json
import logging
import re
from dataclasses import dataclass
from typing import Any

import httpx
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models.ai import LLMCache

log = logging.getLogger(__name__)

_JSON_BLOCK = re.compile(r"\{.*\}", re.DOTALL)


@dataclass
class LLMResult:
    data: dict[str, Any]
    model: str
    cached: bool


def _cache_key(models: list[str], system: str, user: str) -> str:
    return hashlib.sha256(
        json.dumps([models, system, user], ensure_ascii=False).encode()
    ).hexdigest()


def parse_json(text: str) -> dict[str, Any] | None:
    """Достаёт JSON-объект из ответа модели (модели иногда оборачивают его в ```json)."""
    match = _JSON_BLOCK.search(text)
    if not match:
        return None
    try:
        data = json.loads(match.group(0))
    except json.JSONDecodeError:
        return None
    return data if isinstance(data, dict) else None


def llm_available() -> bool:
    return bool(get_settings().openrouter_api_key)


def complete_json(
    db: Session | None, system: str, user: str, max_tokens: int = 900
) -> LLMResult | None:
    settings = get_settings()
    if not settings.openrouter_api_key:
        return None
    models = settings.openrouter_models
    key = _cache_key(models, system, user)
    if db is not None and (hit := db.get(LLMCache, key)) is not None:
        data = parse_json(hit.response)
        if data is not None:
            return LLMResult(data, hit.model, cached=True)

    headers = {
        "Authorization": f"Bearer {settings.openrouter_api_key}",
        "X-Title": "Professional Navigator",
    }
    for model in models:
        try:
            resp = httpx.post(
                f"{settings.openrouter_base_url}/chat/completions",
                headers=headers,
                timeout=settings.llm_timeout_seconds,
                json={
                    "model": model,
                    "messages": [
                        {"role": "system", "content": system},
                        {"role": "user", "content": user},
                    ],
                    "temperature": 0.3,
                    "max_tokens": max_tokens,
                    "response_format": {"type": "json_object"},
                },
            )
            resp.raise_for_status()
            text = resp.json()["choices"][0]["message"]["content"] or ""
        except (httpx.HTTPError, KeyError, IndexError, ValueError) as exc:
            log.warning("LLM %s недоступна: %s", model, exc)
            continue
        data = parse_json(text)
        if data is None:
            log.warning("LLM %s вернула не JSON", model)
            continue
        if db is not None:
            db.merge(LLMCache(key=key, model=model, response=text, meta={}))
            db.flush()
        return LLMResult(data, model, cached=False)
    return None
