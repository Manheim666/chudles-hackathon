"""Runtime configuration. Everything tunable lives here, read from env / .env."""
import os
import secrets
from dataclasses import dataclass, field
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")

DATA_DIR = BASE_DIR / "data"
DATA_DIR.mkdir(exist_ok=True)


def _jwt_secret() -> str:
    if os.getenv("JWT_SECRET"):
        return os.environ["JWT_SECRET"]
    path = DATA_DIR / "jwt_secret"
    if not path.exists():
        path.write_text(secrets.token_hex(32))
    return path.read_text().strip()


def _list(value: str) -> list[str]:
    return [v.strip() for v in value.split(",") if v.strip()]


@dataclass(frozen=True)
class Settings:
    database_url: str = os.getenv("DATABASE_URL", f"sqlite:///{(DATA_DIR / 'app.db').as_posix()}")
    ollama_url: str = os.getenv("OLLAMA_URL", "http://localhost:11434").rstrip("/")
    model_name: str = os.getenv("MODEL_NAME", "gemma4:e4b")
    ollama_timeout: float = float(os.getenv("OLLAMA_TIMEOUT", "240"))
    keep_alive: str = os.getenv("OLLAMA_KEEP_ALIVE", "24h")
    main_temperature: float = float(os.getenv("MAIN_TEMPERATURE", "0.1"))
    tesseract_cmd: str = os.getenv("TESSERACT_CMD", "tesseract")
    ml_url: str = os.getenv("ML_URL", "http://localhost:8001").rstrip("/")
    upload_dir: Path = DATA_DIR / "uploads"
    imap_host: str = os.getenv("IMAP_HOST", "")
    imap_port: int = int(os.getenv("IMAP_PORT", "993"))
    imap_user: str = os.getenv("IMAP_USER", "")
    imap_password: str = os.getenv("IMAP_PASSWORD", "")
    imap_folder: str = os.getenv("IMAP_FOLDER", "INBOX")
    imap_limit: int = int(os.getenv("IMAP_LIMIT", "20"))
    mail_poll_seconds: int = int(os.getenv("MAIL_POLL_SECONDS", "30"))
    jwt_secret: str = field(default_factory=_jwt_secret)
    jwt_ttl_minutes: int = int(os.getenv("JWT_TTL_MINUTES", "480"))
    cors_origins: list[str] = field(default_factory=lambda: _list(os.getenv("CORS_ORIGINS", "http://localhost:3000")))
    cors_origin_regex: str = os.getenv("CORS_ORIGIN_REGEX", r"^https?://(localhost|127\.0\.0\.1)(:\d+)?$")


settings = Settings()
settings.upload_dir.mkdir(parents=True, exist_ok=True)
