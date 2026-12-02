"""Optional LLM adapter reading API credentials strictly from environment variables."""

from __future__ import annotations

import json
import os
from dataclasses import dataclass
from typing import Any

import requests


@dataclass
class LLMConfig:
    provider: str
    model: str
    api_key: str | None


def detect_llm_config() -> LLMConfig:
    """Inspect environment variables for optional live LLM synthesis."""
    provider = os.environ.get("LLM_PROVIDER", "").strip().lower()
    gemini_key = os.environ.get("GEMINI_API_KEY", "").strip()
    openai_key = os.environ.get("OPENAI_API_KEY", "").strip()

    if (provider == "gemini" or not provider) and gemini_key:
        return LLMConfig(
            provider="gemini",
            model=os.environ.get("LLM_MODEL", "gemini-2.5-flash"),
            api_key=gemini_key,
        )
    if (provider == "openai" or not provider) and openai_key:
        return LLMConfig(
            provider="openai",
            model=os.environ.get("LLM_MODEL", "gpt-4.1-mini"),
            api_key=openai_key,
        )
    return LLMConfig(provider="deterministic-ast", model="local-ast-grounded", api_key=None)


def query_llm_json(prompt: str, config: LLMConfig, timeout_sec: int = 45) -> dict[str, Any] | None:
    """Query configured LLM for JSON feature proposals; returns None if unavailable."""
    if not config.api_key:
        return None

    if config.provider == "gemini":
        url = (
            f"https://generativelanguage.googleapis.com/v1beta/models/"
            f"{config.model}:generateContent"
        )
        headers = {
            "Content-Type": "application/json",
            "x-goog-api-key": config.api_key,
        }
        payload = {
            "contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {"responseMimeType": "application/json", "temperature": 0.2},
        }
        resp = requests.post(url, headers=headers, json=payload, timeout=timeout_sec)
        resp.raise_for_status()
        text = resp.json()["candidates"][0]["content"]["parts"][0]["text"]
        return json.loads(text)

    if config.provider == "openai":
        url = "https://api.openai.com/v1/chat/completions"
        headers = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {config.api_key}",
        }
        payload = {
            "model": config.model,
            "messages": [{"role": "user", "content": prompt}],
            "response_format": {"type": "json_object"},
            "temperature": 0.2,
        }
        resp = requests.post(url, headers=headers, json=payload, timeout=timeout_sec)
        resp.raise_for_status()
        text = resp.json()["choices"][0]["message"]["content"]
        return json.loads(text)

    return None
