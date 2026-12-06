"""Multi-provider LLM client with key rotation for generating tasks, solutions, and tests."""

from __future__ import annotations

import json
import os
import re
from dataclasses import dataclass
from typing import Any

import httpx


@dataclass
class LLMConfig:
    """Resolved model API configuration from environment variables."""

    provider: str
    api_keys: list[str]
    model: str
    base_url: str


def resolve_llm_config() -> LLMConfig | None:
    """Resolve Gemini/Gemma or OpenAI-compatible credentials from environment variables."""
    gemini_keys_raw = (
        os.environ.get("GEMINI_API_KEY", "").strip()
        or os.environ.get("GEMMA_API_KEYS", "").strip()
    )
    if gemini_keys_raw:
        keys = [k.strip() for k in gemini_keys_raw.split(",") if k.strip()]
        return LLMConfig(
            provider="gemini",
            api_keys=keys,
            model=os.environ.get("HARBOR_GEMINI_MODEL", "gemini-2.5-flash"),
            base_url=os.environ.get(
                "GEMMA_BASE_URL",
                "https://generativelanguage.googleapis.com/v1beta",
            ).rstrip("/"),
        )

    openai_key = (
        os.environ.get("OPENAI_API_KEY", "").strip()
        or os.environ.get("LLM_API_KEY", "").strip()
    )
    if openai_key:
        keys = [k.strip() for k in openai_key.split(",") if k.strip()]
        return LLMConfig(
            provider="openai",
            api_keys=keys,
            model=os.environ.get("HARBOR_OPENAI_MODEL", "gpt-4o-mini"),
            base_url=os.environ.get("OPENAI_BASE_URL", "https://api.openai.com/v1").rstrip("/"),
        )

    return None


def strip_json_fences(raw: str) -> str:
    """Strip optional markdown code fences around JSON output."""
    text = raw.strip()
    match = re.match(r"^```(?:json)?\s*\n(.*?)\n```$", text, re.DOTALL)
    if match:
        return match.group(1).strip()
    return text


class LLMClient:
    """HTTP client supporting rotated API keys for Gemini and OpenAI-compatible endpoints."""

    def __init__(self, config: LLMConfig, timeout_sec: float = 90.0) -> None:
        self.config = config
        self.timeout_sec = timeout_sec
        self._key_index = 0

    def _next_key(self) -> str:
        key = self.config.api_keys[self._key_index % len(self.config.api_keys)]
        self._key_index += 1
        return key

    def generate_text(self, system_prompt: str, user_prompt: str, temperature: float = 0.4) -> str:
        """Call the configured LLM provider, rotating keys on rate-limit or transient errors."""
        last_error: Exception | None = None
        attempts = max(1, len(self.config.api_keys))

        for _ in range(attempts):
            api_key = self._next_key()
            try:
                if self.config.provider == "gemini":
                    return self._call_gemini(api_key, system_prompt, user_prompt, temperature)
                return self._call_openai(api_key, system_prompt, user_prompt, temperature)
            except httpx.HTTPStatusError as exc:
                last_error = exc
                # 401/403 mean this key is rejected (revoked, suspended project): try the next key.
                if exc.response.status_code in (401, 403, 429, 500, 502, 503, 504):
                    continue
                raise
            except httpx.HTTPError as exc:
                last_error = exc
                continue

        if isinstance(last_error, httpx.HTTPStatusError) and last_error.response.status_code in (401, 403):
            raise RuntimeError(
                f"The {self.config.provider} API rejected every configured key "
                f"({last_error.response.status_code}). Check that the key is valid and its "
                "project is active, or set a different key in .env."
            )
        raise RuntimeError(f"All LLM API attempts failed: {last_error}")

    def generate_json(
        self,
        system_prompt: str,
        user_prompt: str,
        temperature: float = 0.4,
    ) -> dict[str, Any]:
        """Request JSON output and parse it cleanly."""
        raw = self.generate_text(system_prompt, user_prompt, temperature=temperature)
        cleaned = strip_json_fences(raw)
        parsed = json.loads(cleaned, strict=False)
        if not isinstance(parsed, dict):
            raise ValueError("Expected top-level JSON object from LLM.")
        return parsed

    def _call_gemini(
        self,
        api_key: str,
        system_prompt: str,
        user_prompt: str,
        temperature: float,
    ) -> str:
        url = f"{self.config.base_url}/models/{self.config.model}:generateContent"
        headers = {
            "Content-Type": "application/json",
            "x-goog-api-key": api_key,
        }
        payload = {
            "systemInstruction": {"parts": [{"text": system_prompt}]},
            "contents": [{"role": "user", "parts": [{"text": user_prompt}]}],
            "generationConfig": {
                "temperature": temperature,
                "responseMimeType": "application/json",
            },
        }
        with httpx.Client(timeout=self.timeout_sec) as client:
            resp = client.post(url, headers=headers, json=payload)
            resp.raise_for_status()
            data = resp.json()
        candidates = data.get("candidates") or []
        parts = ((candidates[0] if candidates else {}).get("content") or {}).get("parts") or []
        return "".join(part.get("text", "") for part in parts)

    def _call_openai(
        self,
        api_key: str,
        system_prompt: str,
        user_prompt: str,
        temperature: float,
    ) -> str:
        url = f"{self.config.base_url}/chat/completions"
        headers = {"Authorization": f"Bearer {api_key}"}
        payload = {
            "model": self.config.model,
            "temperature": temperature,
            "response_format": {"type": "json_object"},
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
        }
        with httpx.Client(timeout=self.timeout_sec) as client:
            resp = client.post(url, headers=headers, json=payload)
            resp.raise_for_status()
            data = resp.json()
        return data["choices"][0]["message"]["content"]