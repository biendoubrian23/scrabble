"""Provider OpenRouter pour les modèles cloud."""
import asyncio
import httpx
from ai.base import AIProvider


class OpenRouterProvider(AIProvider):
    """Intégration avec OpenRouter API."""

    BASE_URL = "https://openrouter.ai/api/v1"
    MAX_RETRIES = 3
    RETRY_DELAYS = [2, 5, 10]

    def __init__(self, api_key: str):
        self.api_key = api_key
        self.client = httpx.AsyncClient(timeout=60.0)

    async def chat(self, model: str, system_prompt: str, user_prompt: str, max_tokens: int = 300) -> str:
        url = f"{self.BASE_URL}/chat/completions"
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
            "HTTP-Referer": "http://localhost:3000",
            "X-Title": "Scrabble AI Arena",
        }
        payload = {
            "model": model,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            "temperature": 0.7,
        }
        # Les modèles OpenAI o-series et GPT-5+ utilisent max_completion_tokens
        if model.startswith("openai/o") or model.startswith("openai/gpt-5"):
            payload["max_completion_tokens"] = max(max_tokens, 16)
        else:
            payload["max_tokens"] = max_tokens

        last_error = ""
        for attempt in range(self.MAX_RETRIES):
            try:
                response = await self.client.post(url, json=payload, headers=headers)
                response.raise_for_status()
                data = response.json()
                choices = data.get("choices", [])
                if choices:
                    return choices[0].get("message", {}).get("content", "") or ""
                return ""
            except httpx.HTTPStatusError as e:
                status = e.response.status_code
                error_body = e.response.text if e.response else ""
                last_error = f"OpenRouter HTTP {status}: {error_body[:200]}"
                if status == 429 and attempt < self.MAX_RETRIES - 1:
                    await asyncio.sleep(self.RETRY_DELAYS[attempt])
                    continue
                if status == 404:
                    return f'{{"error": "Modèle {model} indisponible (404)"}}'
                if attempt < self.MAX_RETRIES - 1:
                    await asyncio.sleep(self.RETRY_DELAYS[attempt])
                    continue
                return f'{{"error": "{last_error}"}}'
            except Exception as e:
                last_error = str(e)
                if attempt < self.MAX_RETRIES - 1:
                    await asyncio.sleep(self.RETRY_DELAYS[attempt])
                    continue
                return f'{{"error": "OpenRouter error: {last_error}"}}'
        return f'{{"error": "{last_error}"}}'

    async def list_models(self) -> list[str]:
        return [
            # ── Gratuits (confirmés par API OpenRouter) ──
            "mistralai/mistral-small-3.1-24b-instruct:free",
            "google/gemma-3-27b-it:free",
            "meta-llama/llama-3.3-70b-instruct:free",
            "nvidia/nemotron-3-super-120b-a12b:free",
            "qwen/qwen3-4b:free",
            "qwen/qwen3-coder:free",
            # ── OpenAI ──
            "openai/gpt-4o-mini",
            "openai/gpt-4o",
            "openai/gpt-4.1-nano",
            "openai/gpt-4.1-mini",
            "openai/gpt-4.1",
            "openai/o3-mini",
            "openai/o3",
            "openai/o4-mini",
            "openai/gpt-5-nano",
            "openai/gpt-5-mini",
            "openai/gpt-5",
            "openai/gpt-5.1",
            "openai/gpt-5.2",
            "openai/gpt-5.3-chat",
            "openai/gpt-5.4",
            # ── Anthropic ──
            "anthropic/claude-3-haiku",
            "anthropic/claude-3.5-haiku",
            "anthropic/claude-3.5-sonnet",
            "anthropic/claude-3.7-sonnet",
            "anthropic/claude-sonnet-4",
            "anthropic/claude-sonnet-4.5",
            "anthropic/claude-sonnet-4.6",
            "anthropic/claude-haiku-4.5",
            "anthropic/claude-opus-4",
            "anthropic/claude-opus-4.1",
            "anthropic/claude-opus-4.5",
            "anthropic/claude-opus-4.6",
            # ── Google ──
            "google/gemini-2.0-flash-lite-001",
            "google/gemini-2.0-flash-001",
            "google/gemini-2.5-flash-lite",
            "google/gemini-2.5-flash",
            "google/gemini-2.5-pro",
            "google/gemini-3-flash-preview",
            "google/gemini-3-pro-preview",
            "google/gemini-3.1-flash-lite-preview",
            "google/gemini-3.1-pro-preview",
            # ── xAI ──
            "x-ai/grok-3-mini",
            "x-ai/grok-3",
            "x-ai/grok-4-fast",
            "x-ai/grok-4",
            "x-ai/grok-4.1-fast",
            "x-ai/grok-4.20-beta",
            # ── Mistral ──
            "mistralai/mistral-small-3.1-24b-instruct",
            "mistralai/mistral-small-3.2-24b-instruct",
            "mistralai/mistral-medium-3.1",
            "mistralai/mistral-large-2512",
            "mistralai/codestral-2508",
            # ── DeepSeek ──
            "deepseek/deepseek-chat",
            "deepseek/deepseek-chat-v3.1",
            "deepseek/deepseek-r1",
            "deepseek/deepseek-r1-0528",
            "deepseek/deepseek-v3.2",
            # ── Moonshot / Kimi ──
            "moonshotai/kimi-k2",
            "moonshotai/kimi-k2-0905",
            "moonshotai/kimi-k2.5",
            # ── Qwen ──
            "qwen/qwen-2.5-72b-instruct",
            "qwen/qwen3-32b",
            "qwen/qwen3-235b-a22b",
            "qwen/qwen3-coder",
            "qwen/qwen3-max",
            "qwen/qwen3.5-flash-02-23",
            "qwen/qwen3.5-397b-a17b",
            # ── Meta Llama ──
            "meta-llama/llama-3.3-70b-instruct",
            "meta-llama/llama-3.1-8b-instruct",
            "meta-llama/llama-4-maverick",
            "meta-llama/llama-4-scout",
            # ── Autres ──
            "microsoft/phi-4",
            "amazon/nova-micro-v1",
            "amazon/nova-lite-v1",
            "cohere/command-a",
            "inception/mercury-2",
        ]

    async def is_available(self) -> bool:
        if not self.api_key:
            return False
        try:
            headers = {"Authorization": f"Bearer {self.api_key}"}
            response = await self.client.get(f"{self.BASE_URL}/models", headers=headers)
            return response.status_code == 200
        except Exception:
            return False

    async def get_credits(self) -> float | None:
        try:
            headers = {"Authorization": f"Bearer {self.api_key}"}
            response = await self.client.get(
                "https://openrouter.ai/api/v1/auth/key", headers=headers)
            if response.status_code == 200:
                return response.json().get("data", {}).get("limit_remaining")
        except Exception:
            pass
        return None

    async def close(self):
        await self.client.aclose()
