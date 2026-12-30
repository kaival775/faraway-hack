"""
CivicFlow — Unified LLM Helper
===============================
Single interface for all LLM calls using OpenRouter.
Includes automatic fallback across live free OpenRouter models.
"""
import os
import httpx
import logging
from typing import List, Dict, Optional

logger = logging.getLogger("civicflow.llm")

DEFAULT_MODEL = "nvidia/nemotron-3.5-lightning:free"
DEFAULT_FALLBACK_MODELS = [
    "nvidia/nemotron-3-ultra-550b-a55b:free",
    "recursive/flint-v1.1:free",
    "liquid/lfm-3-1.7b:free",
    "google/gemma-4-31b-it:free",
    "google/gemma-4-26b-a4b-it:free",
    "z-ai/glm-5.3:free",
]


class LLMClient:
    """Unified LLM client using OpenRouter API with fallback models."""

    def __init__(self, api_key: Optional[str] = None, model: Optional[str] = None):
        self.api_key = api_key or os.getenv("OPENROUTER_API_KEY", "")
        self.base_url = "https://openrouter.ai/api/v1/chat/completions"
        self.model = model or os.getenv("OPENROUTER_MODEL", DEFAULT_MODEL)
        self.timeout = 45.0
        self.fallback_models = list(DEFAULT_FALLBACK_MODELS)
        self.last_used_model: Optional[str] = None

    async def generate_content(
        self,
        prompt: str,
        system_instruction: Optional[str] = None,
        temperature: float = 0.1,
        max_tokens: int = 1000
    ) -> str:
        """
        Generate content from a prompt, trying fallback models if the main one fails.
        """
        if not self.api_key:
            raise ValueError("OpenRouter API key not configured")

        messages: List[Dict[str, str]] = []
        if system_instruction:
            messages.append({"role": "system", "content": system_instruction})
        messages.append({"role": "user", "content": prompt})

        # Try live defaults before a possibly stale configured model if it's known dead
        models_to_try = [self.model] + [m for m in self.fallback_models if m != self.model]

        last_error = None
        for model in models_to_try:
            logger.info(f"Attempting LLM generation with model: {model}")
            try:
                async with httpx.AsyncClient(timeout=self.timeout) as client:
                    response = await client.post(
                        self.base_url,
                        headers={
                            "Authorization": f"Bearer {self.api_key}",
                            "Content-Type": "application/json",
                            "HTTP-Referer": os.getenv("OPENROUTER_SITE_URL", "https://civicflow.app"),
                            "X-Title": os.getenv("OPENROUTER_SITE_NAME", "CivicFlow"),
                        },
                        json={
                            "model": model,
                            "messages": messages,
                            "temperature": temperature,
                            "max_tokens": max_tokens,
                        },
                    )

                    if response.status_code != 200:
                        error_text = response.text[:300]
                        logger.warning(f"OpenRouter API error for model {model}: {response.status_code} - {error_text}")
                        raise Exception(f"OpenRouter API error {response.status_code}: {error_text}")

                    result = response.json()

                    if "error" in result:
                        raise Exception(result["error"].get("message", "Unknown error"))

                    choices = result.get("choices") or []
                    if not choices:
                        raise Exception("OpenRouter returned empty choices")

                    raw_content = choices[0].get("message", {}).get("content")
                    if not raw_content or not str(raw_content).strip():
                        raise Exception(f"Model {model} returned empty content")

                    content = str(raw_content).strip()
                    self.last_used_model = model
                    logger.info(f"Successfully generated content using model: {model}")
                    return content

            except httpx.TimeoutException as e:
                logger.warning(f"OpenRouter request timeout for model {model}")
                last_error = e
            except Exception as e:
                logger.warning(f"LLM call failed for model {model}: {e}")
                last_error = e

        raise Exception(f"All LLM models failed. Last error: {last_error}")


# Global singleton
_client: Optional[LLMClient] = None


def get_llm_client() -> LLMClient:
    """Get or create the global LLM client."""
    global _client
    if _client is None:
        _client = LLMClient()
    return _client
