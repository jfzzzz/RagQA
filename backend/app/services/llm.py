from __future__ import annotations

import json
from functools import lru_cache
from typing import Iterator

import httpx

from app.core.settings import Settings, get_settings
from app.providers.loader import AIConfigLoader, get_ai_config_loader


class LLMService:
    def __init__(self, settings: Settings, ai_loader: AIConfigLoader) -> None:
        self.settings = settings
        self.ai_loader = ai_loader

    def stream_answer(self, *, prompt: str, model_key: str | None = None) -> Iterator[str]:
        resolved = self.ai_loader.resolve_llm_model(model_key)
        api_key = self.settings.get_env_value(resolved.api_key_env)
        if not api_key:
            raise RuntimeError(f"LLM API key not configured for provider '{resolved.provider_key}'.")

        if resolved.endpoint == "chat_completions":
            yield from self._stream_chat_completions(prompt, resolved, api_key)
            return
        if resolved.endpoint == "responses":
            yield from self._stream_responses(prompt, resolved, api_key)
            return
        raise RuntimeError(f"Unsupported LLM endpoint: {resolved.endpoint}")

    def _stream_chat_completions(self, prompt, resolved, api_key: str) -> Iterator[str]:
        url = f"{resolved.base_url.rstrip('/')}/chat/completions"
        headers = {"Authorization": f"Bearer {api_key}"}
        payload = {
            "model": resolved.model_name,
            "messages": [{"role": "user", "content": prompt}],
            "stream": True,
            "temperature": resolved.temperature,
        }
        if resolved.max_output_tokens is not None:
            payload["max_tokens"] = resolved.max_output_tokens

        with httpx.Client(timeout=resolved.timeout_seconds) as client:
            with client.stream("POST", url, headers=headers, json=payload) as response:
                response.raise_for_status()
                for line in response.iter_lines():
                    if not line or not line.startswith("data: "):
                        continue
                    data = line[6:]
                    if data == "[DONE]":
                        break
                    body = json.loads(data)
                    delta = body.get("choices", [{}])[0].get("delta", {})
                    content = delta.get("content")
                    if content:
                        yield content

    def _stream_responses(self, prompt, resolved, api_key: str) -> Iterator[str]:
        url = f"{resolved.base_url.rstrip('/')}/responses"
        headers = {"Authorization": f"Bearer {api_key}"}
        payload = {
            "model": resolved.model_name,
            "input": prompt,
            "stream": True,
            "temperature": resolved.temperature,
        }
        if resolved.max_output_tokens is not None:
            payload["max_output_tokens"] = resolved.max_output_tokens

        with httpx.Client(timeout=resolved.timeout_seconds) as client:
            with client.stream("POST", url, headers=headers, json=payload) as response:
                response.raise_for_status()
                for line in response.iter_lines():
                    if not line or not line.startswith("data: "):
                        continue
                    data = line[6:]
                    if data == "[DONE]":
                        break
                    body = json.loads(data)
                    if body.get("type") == "response.output_text.delta":
                        delta = body.get("delta")
                        if delta:
                            yield delta


@lru_cache(maxsize=1)
def get_llm_service() -> LLMService:
    return LLMService(get_settings(), get_ai_config_loader())
