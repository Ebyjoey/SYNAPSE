"""Environment-based configuration. Secrets are only ever read from the environment."""

from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=ROOT / ".env", extra="ignore", env_ignore_empty=True)

    environment: str = "development"
    database_url: str = f"sqlite:///{ROOT / 'synapse.db'}"
    jwt_secret: str = "dev-only-insecure-secret-change-me-please"
    jwt_expire_minutes: int = 60
    cors_origins: str = "http://localhost:5173"

    anthropic_api_key: str = ""
    anthropic_model: str = "claude-sonnet-5-6"
    llm_mode: str = "auto"  # auto | claude | mock

    embedding_backend: str = "auto"  # auto | sentence-transformers | tfidf
    data_dir: Path = ROOT / "data"
    models_dir: Path = ROOT / "models"

    seed_demo: bool = True
    demo_password: str = "Synapse-demo-1"

    @property
    def use_claude(self) -> bool:
        if self.llm_mode == "mock":
            return False
        return bool(self.anthropic_api_key)

    def validate_production(self) -> None:
        if self.environment != "production":
            return
        if self.jwt_secret.startswith("dev-only") or len(self.jwt_secret) < 32:
            raise RuntimeError("Set JWT_SECRET (32+ characters) in production")
        if self.seed_demo and self.demo_password == "Synapse-demo-1":
            raise RuntimeError("Set DEMO_PASSWORD or SEED_DEMO=false in production")


@lru_cache
def get_settings() -> Settings:
    return Settings()
