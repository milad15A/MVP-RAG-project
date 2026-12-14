
"""Application settings loaded from environment variables."""

from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    """Small, explicit settings object for the teaching project."""

    # Qdrant Configuration
    qdrant_url: str = "http://localhost:6333"
    qdrant_collection_name: str = "sample_docs"

    # Documents Configuration
    docs_path: Path = BASE_DIR / "sample_docs"

    # Embedding Configuration
    embedding_model: str = "nomic-embed-text"
    ollama_base_url: str = "http://localhost:11434"

    # RAG Configuration
    chunk_size: int = 500
    chunk_overlap: int = 100
    top_k: int = 3
    similarity_threshold: float = 0.35

    # LiteLLM Gateway Configuration
    litellm_api_base: str = "http://litellm.platform.svc.cluster.local:4000"
    litellm_api_key: str = ""
    router_model: str = "qwen-local"

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
    )


@lru_cache
def get_settings() -> Settings:
    return Settings()
