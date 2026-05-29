"""Anthropic Claude provider implementation."""

from __future__ import annotations

import os

from anthropic import AsyncAnthropic

from providers.base import BaseProvider


class ClaudeProvider(BaseProvider):
    """Recommendation provider backed by Anthropic Claude."""

    def __init__(self, model_name: str = "claude-3-5-sonnet-latest") -> None:
        """Initialize Anthropic async client.

        Args:
            model_name: Claude model name to invoke.
        """
        api_key: str | None = os.getenv("ANTHROPIC_API_KEY")
        if not api_key:
            raise ValueError("Missing ANTHROPIC_API_KEY environment variable.")
        self.client: AsyncAnthropic = AsyncAnthropic(api_key=api_key)
        self.model_name: str = model_name

    async def generate_recommendation(self, prompt: str, system_prompt: str) -> str:
        """Generate recommendation JSON using Claude.

        Args:
            prompt: User-context prompt.
            system_prompt: System-level behavior and output constraints.

        Returns:
            Raw model text, expected to be JSON.
        """
        message = await self.client.messages.create(
            model=self.model_name,
            system=system_prompt,
            max_tokens=800,
            temperature=0.4,
            messages=[{"role": "user", "content": prompt}],
        )
        if not message.content:
            raise RuntimeError("Claude returned an empty response.")
        first_block = message.content[0]
        text: str = getattr(first_block, "text", "")
        if not text:
            raise RuntimeError("Claude returned non-text content.")
        return text.strip()
