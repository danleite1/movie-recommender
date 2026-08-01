"""Environment-based runtime configuration."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv


@dataclass(frozen=True)
class Settings:
    """Application settings shared by API services."""

    artifact_dir: Path
    tmdb_api_key: str | None
    tmdb_timeout_seconds: float = 3.0

    @classmethod
    def from_env(cls) -> "Settings":
        """Load settings from environment variables and an optional .env file."""
        load_dotenv()
        return cls(
            artifact_dir=Path(os.getenv("ARTIFACT_DIR", "artifacts")),
            tmdb_api_key=os.getenv("TMDB_API_KEY") or None,
            tmdb_timeout_seconds=float(os.getenv("TMDB_TIMEOUT_SECONDS", "3")),
        )
