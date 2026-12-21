"""Настройки приложения, читаются из переменных окружения и файла .env."""

from functools import lru_cache

from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

DEV_SECRET = "dev-secret-change-me-in-production-0123456789"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_name: str = "Профессиональный навигатор"
    environment: str = "development"

    database_url: str = "postgresql+psycopg://navigator:navigator@localhost:5432/navigator"

    jwt_secret: str = DEV_SECRET
    jwt_algorithm: str = "HS256"
    jwt_expire_minutes: int = 60 * 24 * 7

    # Демо-входы по ролям без пароля: удобно для защиты, выключается в продакшене.
    demo_login_enabled: bool = True

    # Адрес сайта для ссылок в письмах (восстановление пароля).
    public_url: str = "http://localhost:5173"

    # Почта оператора. Пустой SMTP_HOST в разработке: ссылка пишется в лог вместо письма.
    smtp_host: str = ""
    smtp_port: int = 587
    smtp_user: str = ""
    smtp_password: str = ""
    smtp_from: str = "navigator@localhost"
    smtp_starttls: bool = True
    # Шифрованное соединение с первой секунды (SMTPS). None — по порту: 465 → SSL, иначе STARTTLS.
    smtp_ssl: bool | None = None

    password_reset_minutes: int = 60
    login_code_minutes: int = 10

    cors_origins: list[str] = ["http://localhost:5173", "http://127.0.0.1:5173"]

    # Учебный набор возможностей с придуманными датами. В боевом режиме выключается:
    # школьник видит только события партнёров и найденные сборщиком на реальных сайтах.
    show_demo_data: bool = True

    # Эмбеддинги: auto (модель, при недоступности — hashing), fastembed или hashing.
    embeddings_backend: str = "auto"

    # LLM через OpenRouter. Пустой ключ = офлайн-режим с шаблонными объяснениями.
    openrouter_api_key: str = ""
    openrouter_base_url: str = "https://openrouter.ai/api/v1"
    openrouter_models: list[str] = [
        "meta-llama/llama-3.3-70b-instruct:free",
        "deepseek/deepseek-chat-v3-0324:free",
        "qwen/qwen-2.5-72b-instruct:free",
    ]
    llm_timeout_seconds: float = 25.0

    @model_validator(mode="after")
    def _production_secret(self) -> "Settings":
        """В продакшене нельзя запускаться с открытым секретом из репозитория."""
        if self.environment == "production" and (
            self.jwt_secret == DEV_SECRET or len(self.jwt_secret) < 32
        ):
            raise ValueError("Задайте JWT_SECRET длиной от 32 символов для ENVIRONMENT=production")
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()
