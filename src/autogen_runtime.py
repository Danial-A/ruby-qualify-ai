"""
LLM Client wrapper for Azure OpenAI integration.
Provides a clean interface for making LLM calls with proper configuration.
"""

import time
from typing import Optional
from pydantic import BaseModel
from openai import AsyncAzureOpenAI
from src.config import config
from src.infrastructure.logging_config import get_logger


class LLMClient:
    """Wrapper for Azure OpenAI async client"""

    def __init__(
        self,
        endpoint: Optional[str] = None,
        api_key: Optional[str] = None,
        deployment: Optional[str] = None,
        api_version: Optional[str] = None,
    ):
        """
        Initialize LLM client with Azure OpenAI configuration.

        Args:
            endpoint: Azure OpenAI endpoint URL
            api_key: Azure OpenAI API key
            deployment: Azure OpenAI deployment name
            api_version: Azure OpenAI API version
        """
        self.endpoint = endpoint or config.AZURE_OPENAI_ENDPOINT
        self.api_key = api_key or config.AZURE_OPENAI_API_KEY
        self.deployment = deployment or config.AZURE_OPENAI_DEPLOYMENT
        self.api_version = api_version or config.AZURE_OPENAI_API_VERSION

        self.logger = get_logger("llm_client")

        if not self.endpoint or not self.api_key:
            raise ValueError(
                "Azure OpenAI endpoint and API key must be provided either "
                "through constructor or environment variables "
                "(AZURE_OPENAI_ENDPOINT, AZURE_OPENAI_API_KEY)"
            )

        self.client = AsyncAzureOpenAI(
            azure_endpoint=self.endpoint, api_key=self.api_key, api_version=self.api_version
        )

    async def create_completion(
        self,
        messages: list[dict[str, str]],
        temperature: float | None = None,
        max_tokens: int | None = None,
        response_format: type[BaseModel] | None = None,
    ) -> str | BaseModel:
        """
        Create a chat completion using Azure OpenAI.

        Args:
            messages: List of message dicts with 'role' and 'content'
            temperature: Sampling temperature (uses config default if None)
            max_tokens: Max tokens to generate (uses config default if None)

        Returns:
            The completion text
        """
        start_time = time.perf_counter()

        # Log request details
        self.logger.info(
            f"Making LLM API call - Messages: {len(messages)}, "
            f"Temperature: {temperature or config.LLM_TEMPERATURE}, "
            f"Max tokens: {max_tokens or config.LLM_MAX_TOKENS}"
        )

        # Log message preview (first 100 chars of last user message)
        user_messages = [m for m in messages if m.get("role") == "user"]
        if user_messages:
            last_user_msg = user_messages[-1].get("content", "")
            preview = last_user_msg[:100] + ("..." if len(last_user_msg) > 100 else "")
            self.logger.debug("User message preview: %s", preview)

        try:
            # Use different API method based on structured output
            if response_format:
                # Use parse() for structured outputs
                self.logger.debug(
                    "Using structured output with schema: %s", response_format.__name__
                )
                response = await self.client.beta.chat.completions.parse(
                    model=self.deployment,
                    messages=messages,
                    temperature=temperature or config.LLM_TEMPERATURE,
                    max_tokens=max_tokens or config.LLM_MAX_TOKENS,
                    response_format=response_format,
                )
            else:
                # Use create() for regular text responses
                response = await self.client.chat.completions.create(
                    model=self.deployment,
                    messages=messages,
                    temperature=temperature or config.LLM_TEMPERATURE,
                    max_tokens=max_tokens or config.LLM_MAX_TOKENS,
                )

            elapsed_ms = (time.perf_counter() - start_time) * 1000

            # Handle structured output
            if response_format:
                # Parse structured response
                parsed_content = response.choices[0].message.parsed
                self.logger.info("Structured LLM response parsed successfully")
                content = parsed_content
            else:
                content = response.choices[0].message.content
                self.logger.info("LLM Response: %s", content)
            # Log response details
            self.logger.info(
                f"LLM API call completed - Time: {elapsed_ms:.2f}ms, "
                f"Response length: {len(content)} chars, "
                f"Finish reason: {response.choices[0].finish_reason}"
            )

            if hasattr(response, "usage") and response.usage:
                self.logger.debug(
                    f"Token usage - Prompt: {response.usage.prompt_tokens}, "
                    f"Completion: {response.usage.completion_tokens}, "
                    f"Total: {response.usage.total_tokens}"
                )

            # Log response preview
            if isinstance(content, str):
                preview = content[:150] + ("..." if len(content) > 150 else "")
                self.logger.debug("Response preview: %s", preview)
            else:
                self.logger.debug("Structured response: %s", content.model_dump())

            return content

        except Exception as e:
            elapsed_ms = (time.perf_counter() - start_time) * 1000
            self.logger.error(
                f"LLM API call failed after {elapsed_ms:.2f}ms: {str(e)}", exc_info=True
            )
            raise


def get_llm_client() -> LLMClient:
    """Factory function to get LLM client instance"""
    return LLMClient()
