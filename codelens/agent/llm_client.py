"""Async client for OpenAI-compatible chat completions."""
import json
from collections.abc import AsyncIterator

import httpx

from codelens.config import Settings


class LLMClient:
    def __init__(self, settings: Settings):
        self.settings = settings

    def _client(self):
        return httpx.AsyncClient(base_url=self.settings.base_url.rstrip("/") + "/",
            timeout=self.settings.request_timeout,
            headers={"Authorization": "Bearer " + self.settings.api_key})

    async def chat(self, messages, tools=None, temperature=0.2) -> dict:
        payload = dict(model=self.settings.model, messages=messages, temperature=temperature)
        if tools:
            payload["tools"] = tools
        async with self._client() as client:
            response = await client.post("chat/completions", json=payload)
            response.raise_for_status()
            return response.json()["choices"][0]["message"]

    async def chat_stream(self, messages, temperature=0.2) -> AsyncIterator[str]:
        payload = dict(model=self.settings.model, messages=messages,
                       temperature=temperature, stream=True)
        async with self._client() as client:
            async with client.stream("POST", "chat/completions", json=payload) as response:
                response.raise_for_status()
                async for line in response.aiter_lines():
                    if not line.startswith("data:"):
                        continue
                    data = line[5:].strip()
                    if data == "[DONE]":
                        break
                    if data:
                        for choice in json.loads(data).get("choices", []):
                            delta = choice.get("delta", {}).get("content")
                            if delta:
                                yield delta
