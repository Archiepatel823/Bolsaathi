from pydantic_settings import BaseSettings, SettingsConfigDict
from pydantic import Field


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file='.env', extra='ignore')
    gemini_api_key: str = ''
    gemini_model: str = 'gemini-3.8-live'
    database_url: str = 'sqlite:///./bolsaathi.db'
    database_schema: str | None = Field(default=None, pattern=r'^[a-z_][a-z0-9_]{0,62}$')
    cors_origins: list[str] = ["http://localhost:5173", "http://127.0.0.1:5173", "https://bolsaathi-wn6x.vercel.app/"]
    log_dir: str = 'logs'
    log_max_bytes: int = 5_242_880
    log_backup_count: int = 3
    voice_timeout_seconds: int = 900
    agent_instruction_file: str = ''


settings = Settings()
