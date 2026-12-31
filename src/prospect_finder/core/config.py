from typing import Literal

from pydantic import HttpUrl, PositiveInt, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    database_url: str
    session_expire_seconds: PositiveInt = 604800
    environment: Literal["local", "prod", "production"] = "production"
    cors_origins: str | None = None

    @field_validator("cors_origins")
    @classmethod
    def validate_origins(cls, value: str | None) -> str | None:
        if not value:
            return value
        origins: list[str] = []
        for item in value.split(","):
            url = HttpUrl(item.strip())
            if (
                url.username
                or url.password
                or "*" in str(url)
                or url.path != "/"
                or url.query is not None
                or url.fragment is not None
            ):
                raise ValueError("CORS_ORIGINS must contain exact HTTP(S) origins")
            origins.append(str(url).rstrip("/"))
        return ",".join(origins)

    @property
    def allowed_origins(self) -> list[str]:
        if self.cors_origins is not None:
            return self.cors_origins.split(",") if self.cors_origins else []
        if self.environment != "local":
            return []
        return [
            f"http://{host}:{port}"
            for host in ("localhost", "127.0.0.1")
            for port in (3000, 5173)
        ]

    smtp_host: str = ""
    smtp_port: str = ""
    smtp_timeout: str = ""
    smtp_test_recipient: str = ""
    sender_account_encryption_key: SecretStr = SecretStr("")

    tavily_api_key: SecretStr = SecretStr("")
    openrouter_api_key: SecretStr = SecretStr("")
    openrouter_model: str = ""
    ai_request_timeout: str = ""

    @property
    def secure_cookies(self) -> bool:
        return self.environment != "local"

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )


settings: Settings = Settings.model_validate({})
