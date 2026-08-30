from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

_ENV_FILE = Path(__file__).resolve().parent.parent / ".env"


class Settings(BaseSettings):
    database_url: str
    app_env: str = "development"
    log_level: str = "INFO"
    groq_api_key: str = ""
    model_name: str = "openai/gpt-oss-20b"
    razorpay_key_id: str = ""
    razorpay_key_secret: str = ""
    cors_allowed_origins: str = "http://localhost:5173"
    

    model_config = SettingsConfigDict(
        env_file=_ENV_FILE,
        env_file_encoding="utf-8",
        case_sensitive=False,
        protected_namespaces=(),
    )


settings = Settings()