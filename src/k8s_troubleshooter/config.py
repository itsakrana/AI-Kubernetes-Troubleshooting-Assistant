from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    gemini_api_key: str | None = Field(default=None, exclude=True)
    gemini_model: str = "gemini-2.5-flash"
    k8s_context: str | None = None
    k8s_namespace: str = "default"
    max_log_lines: int = Field(default=200, ge=1, le=2000)
    max_report_bytes: int = Field(default=1_048_576, ge=1024, le=10_485_760)
    ai_enabled: bool = False
    host: str = "127.0.0.1"
    port: int = 8000

    @property
    def ai_configured(self) -> bool:
        return bool(self.gemini_api_key and self.ai_enabled)


@lru_cache
def get_settings() -> Settings:
    return Settings()
