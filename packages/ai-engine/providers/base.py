"""Provider abstraction for recommendation generation."""

from abc import ABC, abstractmethod


class BaseProvider(ABC):
    """Abstract base class for AI providers."""

    @abstractmethod
    async def generate_recommendation(self, prompt: str, system_prompt: str) -> str:
        """Generate a recommendation JSON string from user and system prompts.

        Args:
            prompt: User prompt containing contextual recommendation inputs.
            system_prompt: System prompt defining output constraints and policy.

        Returns:
            Raw JSON string response from the model.
        """
