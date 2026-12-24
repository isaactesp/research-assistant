"""Access to the models: OpenAI writes the answers, NVIDIA creates the embeddings."""
from functools import cached_property
from typing import Literal, TypeVar

import numpy as np
from openai import OpenAI
from pydantic import BaseModel

from app.config import Settings
from app.logging_setup import get_logger

logger = get_logger("agents")

T = TypeVar("T", bound=BaseModel)

NVIDIA_BASE_URL = "https://integrate.api.nvidia.com/v1"  # compatible with the openai client
EMBEDDING_BATCH = 64
EMBEDDING_RETRIES = 5  # the free endpoint limits requests per minute


class LLMError(RuntimeError):
    """The model is not configured or did not return a usable answer."""


class LLM:
    def __init__(self, settings: Settings):
        self.settings = settings

    @cached_property
    def client(self) -> OpenAI:
        # created on first use, so the api can start without a key
        if not self.settings.openai_api_key:
            raise LLMError("OPENAI_API_KEY is not set. Add it to the .env file and restart.")
        return OpenAI(api_key=self.settings.openai_api_key)

    @cached_property
    def embedding_client(self) -> OpenAI:
        if not self.settings.nvidia_api_key:
            raise LLMError("NVIDIA_API_KEY is not set. Add it to the .env file and restart.")
        return OpenAI(
            api_key=self.settings.nvidia_api_key, base_url=NVIDIA_BASE_URL,
            max_retries=EMBEDDING_RETRIES,
        )

    def complete(self, system: str, user: str) -> str:
        """Free text answer."""
        response = self.client.chat.completions.create(**self._request(system, user))
        self._log_usage(response.usage)
        content = response.choices[0].message.content
        if not content:
            raise LLMError("The model returned an empty answer.")
        return content.strip()

    def parse(self, system: str, user: str, schema: type[T]) -> T:
        """Answer validated against a pydantic schema."""
        response = self.client.chat.completions.parse(
            **self._request(system, user), response_format=schema
        )
        self._log_usage(response.usage)
        parsed = response.choices[0].message.parsed
        if parsed is None:
            raise LLMError("The model did not return the expected structure.")
        return parsed

    def embed(self, texts: list[str], input_type: Literal["passage", "query"]) -> np.ndarray:
        """One embedding per row. Passages and queries are embedded differently."""
        vectors: list[list[float]] = []
        for start in range(0, len(texts), EMBEDDING_BATCH):
            response = self.embedding_client.embeddings.create(
                model=self.settings.embedding_model,
                input=texts[start : start + EMBEDDING_BATCH],
                encoding_format="float",
                extra_body={"input_type": input_type},
            )
            vectors += [item.embedding for item in response.data]
        logger.info("embedded %d texts with %s", len(texts), self.settings.embedding_model)
        return np.array(vectors, dtype="float32")

    def _request(self, system: str, user: str) -> dict:
        request = {
            "model": self.settings.llm_model,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
        }
        if self.settings.llm_temperature is not None:
            request["temperature"] = self.settings.llm_temperature
        return request

    def _log_usage(self, usage) -> None:
        if usage:
            logger.info(
                "%s used %d input + %d output tokens",
                self.settings.llm_model, usage.prompt_tokens, usage.completion_tokens,
            )
