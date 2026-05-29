"""Google Gemini provider implementation."""

from __future__ import annotations

import asyncio
import logging
import os

import google.generativeai as genai

from providers.base import BaseProvider

logger: logging.Logger = logging.getLogger("openvibe-ai.gemini")


class GeminiProvider(BaseProvider):
    """Recommendation provider backed by Google Gemini."""

    def __init__(self, model_name: str = "gemini-2.5-flash-lite") -> None:
        """Initialize Gemini client configuration.

        Args:
            model_name: Gemini model name to invoke.
        """
        api_key: str | None = os.getenv("GEMINI_API_KEY")
        if not api_key:
            raise ValueError("Missing GEMINI_API_KEY environment variable.")
        genai.configure(api_key=api_key)
        self.model_name: str = model_name

    async def generate_recommendation(self, prompt: str, system_prompt: str) -> str:
        """Generate recommendation JSON using Gemini.

        Args:
            prompt: User-context prompt.
            system_prompt: System-level behavior and output constraints.

        Returns:
            Raw model text, expected to be JSON.
        """
        model: genai.GenerativeModel = genai.GenerativeModel(
            model_name=self.model_name,
            system_instruction=system_prompt,
        )

        response = await asyncio.to_thread(model.generate_content, prompt)
        if not response or not getattr(response, "text", None):
            raise RuntimeError("Gemini returned an empty response.")
        response_text: str = response.text.strip()
        logger.info("Gemini full response: %s", response_text)
        return response_text
