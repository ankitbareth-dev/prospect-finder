from typing import Literal

from pydantic import PositiveInt
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    database_url: str
    session_expire_seconds: PositiveInt = 604800
    environment: Literal["local", "prod", "production"] = "production"

    @property
    def secure_cookies(self) -> bool:
        return self.environment != "local"

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )


settings: Settings = Settings.model_validate({})
