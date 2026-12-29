from typing import Annotated
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from pydantic import Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

Hour = Annotated[int, Field(ge=0, le=23)]


class Settings(BaseSettings):
    """All NOC settings, read from environment variables or the .env file.

    Pydantic checks every value's type when the NOC starts, so a typo like
    WARNING_PERCENT=8O stops the NOC with a clear error instead of failing later.
    """

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    # Probes
    api_key: SecretStr = SecretStr("")

    # Database
    database_url: str = "sqlite:///cnoc.db"

    # Disk status limits
    warning_percent: int = 80
    critical_percent: int = 90
    offline_hours: int = 2

    # Slack
    slack_webhook_url: SecretStr = SecretStr("")
    slack_report_hours: list[Hour] = [8, 12, 16]
    slack_report_timezone: str = "America/Los_Angeles"

    # Microsoft login
    ms_tenant_id: str = ""
    ms_client_id: str = ""
    ms_client_secret: SecretStr = SecretStr("")
    ms_redirect_uri: str = "http://localhost:8000/auth/callback"

    # Login session
    session_secret: SecretStr = SecretStr("")
    session_hours: int = 8
    session_https_only: bool = True

    @field_validator("slack_report_timezone")
    @classmethod
    def timezone_must_exist(cls, value: str) -> str:
        try:
            ZoneInfo(value)
        except ZoneInfoNotFoundError as error:
            raise ValueError(f"unknown time zone: {value!r}, use a name like America/Los_Angeles") from error
        return value

settings = Settings()
