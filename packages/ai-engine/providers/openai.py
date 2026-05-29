"""OpenAI provider implementation."""

from __future__ import annotations

import os

from openai import AsyncOpenAI

from providers.base import BaseProvider


class OpenAIProvider(BaseProvider):
    """Recommendation provider backed by OpenAI."""

    def __init__(self, model_name: str = "gpt-4o-mini") -> None:
        """Initialize OpenAI async client.

        Args:
            model_name: OpenAI model name to invoke.
        """
        api_key: str | None = os.getenv("OPENAI_API_KEY")
        if not api_key:
            raise ValueError("Missing OPENAI_API_KEY environment variable.")
        self.client: AsyncOpenAI = AsyncOpenAI(api_key=api_key)
        self.model_name: str = model_name

    async def generate_recommendation(self, prompt: str, system_prompt: str) -> str:
        """Generate recommendation JSON using OpenAI.

        Args:
            prompt: User-context prompt.
            system_prompt: System-level behavior and output constraints.

        Returns:
            Raw model text, expected to be JSON.
        """
        completion = await self.client.chat.completions.create(
            model=self.model_name,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": prompt},
            ],
            temperature=0.4,
        )
        content: str | None = completion.choices[0].message.content
        if not content:
            raise RuntimeError("OpenAI returned an empty response.")
        return content.strip()
