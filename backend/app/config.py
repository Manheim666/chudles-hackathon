"""Runtime configuration. Everything tunable lives here, read from env / .env."""
import os
from dataclasses import dataclass, field
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")

DATA_DIR = BASE_DIR / "data"
DATA_DIR.mkdir(exist_ok=True)


def _list(value: str) -> list[str]:
    return [v.strip() for v in value.split(",") if v.strip()]


@dataclass(frozen=True)
class Settings:
    database_url: str = os.getenv("DATABASE_URL", f"sqlite:///{(DATA_DIR / 'app.db').as_posix()}")
    ollama_url: str = os.getenv("OLLAMA_URL", "http://localhost:11434").rstrip("/")
    model_name: str = os.getenv("MODEL_NAME", "gemma4:e4b")
    votes_k: int = int(os.getenv("VOTES_K", "5"))
    default_threshold: int = int(os.getenv("AUTO_ROUTE_THRESHOLD", "85"))
    ollama_timeout: float = float(os.getenv("OLLAMA_TIMEOUT", "240"))
    main_temperature: float = float(os.getenv("MAIN_TEMPERATURE", "0.1"))
    vote_temperature: float = float(os.getenv("VOTE_TEMPERATURE", "0.7"))
    upload_dir: Path = DATA_DIR / "uploads"
    cors_origins: list[str] = field(default_factory=lambda: _list(os.getenv("CORS_ORIGINS", "http://localhost:3000")))


settings = Settings()
settings.upload_dir.mkdir(parents=True, exist_ok=True)
