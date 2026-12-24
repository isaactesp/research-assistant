"""Application settings, read once from the environment (and the root .env)."""
import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

BACKEND_DIR = Path(__file__).resolve().parents[1]
load_dotenv(BACKEND_DIR.parent / ".env")


@dataclass(frozen=True)
class Settings:
    openai_api_key: str
    nvidia_api_key: str
    llm_model: str
    llm_temperature: float | None
    embedding_model: str
    data_dir: Path
    cors_origins: list[str]
    max_upload_mb: int

    @property
    def documents_dir(self) -> Path:
        return self.data_dir / "documents"

    @property
    def conversations_db(self) -> Path:
        return self.data_dir / "conversations.db"

    @property
    def logs_dir(self) -> Path:
        return self.data_dir / "logs"


def load_settings() -> Settings:
    temperature = os.getenv("LLM_TEMPERATURE", "0.2").strip()
    origins = os.getenv("CORS_ORIGINS", "http://localhost:3000")
    return Settings(
        openai_api_key=os.getenv("OPENAI_API_KEY", "").strip(),
        nvidia_api_key=os.getenv("NVIDIA_API_KEY", "").strip(),
        llm_model=os.getenv("LLM_MODEL") or "gpt-4o-mini",
        llm_temperature=float(temperature) if temperature else None,
        embedding_model=os.getenv("EMBEDDING_MODEL") or "nvidia/nemotron-3.5-embed-1b",
        data_dir=Path(os.getenv("DATA_DIR") or BACKEND_DIR / "data"),
        cors_origins=[o.strip() for o in origins.split(",") if o.strip()],
        max_upload_mb=int(os.getenv("MAX_UPLOAD_MB") or 25),
    )
