"""Configuration loader for CodeLens."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv


@dataclass(frozen=True)
class Settings:
    """Runtime settings loaded from environment variables."""

    api_key: str = ""
    base_url: str = "https://api.openai.com/v1"
    model: str = "gpt-4o-mini"
    embedding_api_key: str = ""
    embedding_base_url: str = ""
    embedding_model: str = ""
    host: str = "127.0.0.1"
    port: int = 8000
    max_agent_steps: int = 5
    cache_dir: Path = Path(".codelens_cache")
    request_timeout: float = 45.0
    allowed_root: Path | None = None
    demo_mode: bool = False
    local_embedding_model: str = ""

    @property
    def llm_enabled(self) -> bool:
        return bool(self.api_key.strip())

    @property
    def remote_embedding_enabled(self) -> bool:
        key = self.embedding_api_key.strip() or self.api_key.strip()
        return bool(key and self.embedding_model.strip())

    @property
    def effective_embedding_key(self) -> str:
        return self.embedding_api_key.strip() or self.api_key.strip()

    @property
    def effective_embedding_base_url(self) -> str:
        return (self.embedding_base_url.strip() or self.base_url.strip()).rstrip("/")


def load_settings(env_file: str | Path | None = None) -> Settings:
    """Load settings from optional .env file and OS environment."""
    if env_file is not None:
        load_dotenv(env_file, override=False)
    else:
        load_dotenv(override=False)

    raw_allowed = os.getenv("CODELENS_ALLOWED_ROOT", "").strip()
    return Settings(
        api_key=os.getenv("CODELENS_API_KEY", "").strip(),
        base_url=os.getenv("CODELENS_BASE_URL", "https://api.openai.com/v1").strip().rstrip("/"),
        model=os.getenv("CODELENS_MODEL", "gpt-4o-mini").strip(),
        embedding_api_key=os.getenv("CODELENS_EMBEDDING_API_KEY", "").strip(),
        embedding_base_url=os.getenv("CODELENS_EMBEDDING_BASE_URL", "").strip().rstrip("/"),
        embedding_model=os.getenv("CODELENS_EMBEDDING_MODEL", "").strip(),
        host=os.getenv("CODELENS_HOST", "127.0.0.1").strip(),
        port=int(os.getenv("CODELENS_PORT", "8000")),
        max_agent_steps=max(1, min(12, int(os.getenv("CODELENS_MAX_AGENT_STEPS", "5")))),
        cache_dir=Path(os.getenv("CODELENS_CACHE_DIR", ".codelens_cache")),
        request_timeout=float(os.getenv("CODELENS_REQUEST_TIMEOUT", "45.0")),
        allowed_root=Path(raw_allowed).expanduser().resolve() if raw_allowed else None,
        demo_mode=os.getenv("CODELENS_DEMO_MODE", "").strip().lower() in {"1", "true", "yes"},
        local_embedding_model=os.getenv("CODELENS_LOCAL_EMBEDDING_MODEL", "").strip(),
    )
