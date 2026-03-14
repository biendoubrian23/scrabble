"""Interface commune pour les providers AI."""
from abc import ABC, abstractmethod


class AIProvider(ABC):
    """Interface abstraite pour un provider AI."""

    @abstractmethod
    async def chat(self, model: str, system_prompt: str, user_prompt: str, max_tokens: int = 300) -> str:
        ...

    @abstractmethod
    async def list_models(self) -> list[str]:
        ...

    @abstractmethod
    async def is_available(self) -> bool:
        ...
