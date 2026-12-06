"""Application configuration using Pydantic Settings."""

from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Runtime configuration loaded from environment variables."""

    model_config = SettingsConfigDict(
        env_prefix="WatchTower_",
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    env: str = "development"
    log_level: str = "INFO"

    database_url: str = "postgresql+asyncpg://watchtower:watchtower_dev_password@localhost:5432/watchtower"
    test_database_url: str = "sqlite+aiosqlite:///:memory:"
    redis_url: str = "redis://localhost:6379/0"

    policy_path: Path = Path("src/watchtower/policies/definitions/default_v1.yaml")
    dataset_version: str = "synthetic-v1.0.0"

    api_host: str = "0.0.0.0"
    api_port: int = 8000
    cors_origins: list[str] = [
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ]
    demo_reviewer_token: str = "watchtower-demo-reviewer-token"
    demo_reviewer_id: str = "reviewer-local-demo"


def get_settings() -> Settings:
    """Return a Settings instance."""
    return Settings()
