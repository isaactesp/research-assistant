from pathlib import Path

import numpy as np
import pytest

from app.agents.critic import Critique
from app.agents.editor import SYSTEM_PROMPT as EDITOR_PROMPT
from app.agents.researcher import REWRITE_PROMPT
from app.config import Settings
from app.services.llm import LLMError

VOCABULARY = ["cat", "dog", "moon", "sun"]


class FakeLLM:
    """Offline stand-in: embeds by counting words, and answers with fixed texts."""

    def __init__(self, settings: Settings):
        self.settings = settings
        self.critique = Critique(has_gaps=False, feedback="")
        self.fail_on: set[str] = set()
        self.prompts: dict[str, str] = {}
        self.embedded: list[str] = []

    def complete(self, system: str, user: str) -> str:
        kind = {REWRITE_PROMPT: "rewrite", EDITOR_PROMPT: "edit"}.get(system, "summarize")
        self._record(kind, user)
        return {"rewrite": "tell me about the moon", "edit": "edited", "summarize": "draft"}[kind]

    def parse(self, system, user, schema):
        self._record("critique", user)
        return self.critique

    def embed(self, texts: list[str], input_type: str) -> np.ndarray:
        self.embedded.append(input_type)
        rows = [[t.lower().count(word) for word in VOCABULARY] + [0.1] for t in texts]
        return np.array(rows, dtype="float32")

    def _record(self, kind: str, prompt: str) -> None:
        self.prompts[kind] = prompt
        if kind in self.fail_on:
            raise LLMError(f"{kind} failed")


@pytest.fixture
def settings(tmp_path: Path) -> Settings:
    return Settings(
        openai_api_key="", nvidia_api_key="", llm_model="fake", llm_temperature=None,
        embedding_model="fake-embed",
        data_dir=tmp_path, cors_origins=["http://localhost:3000"], max_upload_mb=1,
    )


@pytest.fixture
def llm(settings) -> FakeLLM:
    return FakeLLM(settings)
