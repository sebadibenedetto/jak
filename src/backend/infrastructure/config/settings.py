"""Configuración por variables de entorno (.env). Nada de secretos en el código."""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=BACKEND_DIR / ".env", env_file_encoding="utf-8", extra="ignore")

    # --- Hardware ---------------------------------------------------------
    serial_port: str = "auto"          # "auto", "COM3", "/dev/ttyACM0" o "simulator"
    serial_baud: int = 115200

    # --- Persistencia -----------------------------------------------------
    database_path: Path = BACKEND_DIR / "data" / "central.db"
    history_retention_days: int = 400

    # --- Seguridad --------------------------------------------------------
    google_client_id: str = ""
    allowed_emails: str = ""            # "ana@gmail.com,juan@gmail.com"
    session_secret: str = Field(default="", min_length=0)
    session_hours: int = 24 * 30
    cookie_secure: bool = True          # False solo en desarrollo por http://localhost
    dev_login_enabled: bool = False     # atajo local sin Google: ¡nunca en producción!
    cors_origins: str = "http://localhost:5173"

    # --- Notificaciones ---------------------------------------------------
    telegram_bot_token: str = ""
    telegram_chat_ids: str = ""         # valor inicial; luego se edita desde la web

    # --- Frontend compilado (opcional: el backend sirve la PWA) -----------
    frontend_dist: Path = BACKEND_DIR.parent / "frontend" / "dist"

    @field_validator("allowed_emails")
    @classmethod
    def _normalize_emails(cls, value: str) -> str:
        return ",".join(email.strip().lower() for email in value.split(",") if email.strip())

    @property
    def allowed_email_set(self) -> frozenset[str]:
        return frozenset(email for email in self.allowed_emails.split(",") if email)

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @property
    def initial_chat_ids(self) -> list[str]:
        return [chat.strip() for chat in self.telegram_chat_ids.split(",") if chat.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
