from typing import Literal

from pydantic import PositiveInt, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    database_url: str
    session_expire_seconds: PositiveInt = 604800
    environment: Literal["local", "prod", "production"] = "production"

    smtp_host: str = ""
    smtp_port: str = ""
    smtp_timeout: str = ""
    smtp_test_recipient: str = ""
    sender_account_encryption_key: SecretStr = SecretStr("")

    @property
    def secure_cookies(self) -> bool:
        return self.environment != "local"

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )


settings: Settings = Settings.model_validate({})
