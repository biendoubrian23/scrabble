"""Provider Ollama pour les modèles locaux."""
import httpx
from ai.base import AIProvider


class OllamaProvider(AIProvider):
    """Intégration avec Ollama (modèles locaux)."""

    def __init__(self, base_url: str = "http://localhost:11434"):
        self.base_url = base_url.rstrip("/")
        self.client = httpx.AsyncClient(timeout=120.0)

    async def chat(self, model: str, system_prompt: str, user_prompt: str, max_tokens: int = 300) -> str:
        url = f"{self.base_url}/api/chat"
        payload = {
            "model": model,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            "stream": False,
            "options": {
                "num_predict": max_tokens,
                "temperature": 0.7,
            },
        }
        try:
            response = await self.client.post(url, json=payload)
            response.raise_for_status()
            data = response.json()
            return data.get("message", {}).get("content", "")
        except httpx.HTTPStatusError as e:
            return f'{{"error": "Ollama HTTP error: {e.response.status_code}"}}'
        except httpx.ConnectError:
            return '{"error": "Ollama non accessible. Lancez: ollama serve"}'
        except Exception as e:
            return f'{{"error": "Ollama error: {str(e)}"}}'

    async def list_models(self) -> list[str]:
        try:
            response = await self.client.get(f"{self.base_url}/api/tags")
            response.raise_for_status()
            return [m["name"] for m in response.json().get("models", [])]
        except Exception:
            return []

    async def list_models_with_details(self) -> list[dict]:
        try:
            response = await self.client.get(f"{self.base_url}/api/tags")
            response.raise_for_status()
            result = []
            for m in response.json().get("models", []):
                size_bytes = m.get("size", 0)
                size_gb = size_bytes / (1024 ** 3)
                size_str = f"{size_gb:.1f} GB" if size_gb >= 1 else f"{size_bytes / (1024 ** 2):.0f} MB"
                result.append({"name": m["name"], "size": size_str, "size_bytes": size_bytes})
            return result
        except Exception:
            return []

    async def is_available(self) -> bool:
        try:
            response = await self.client.get(f"{self.base_url}/api/tags")
            return response.status_code == 200
        except Exception:
            return False

    async def close(self):
        await self.client.aclose()
