from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """All NOC settings, read from environment variables or the .env file.

    Pydantic checks every value's type when the NOC starts, so a typo like
    WARNING_PERCENT=8O stops the NOC with a clear error instead of failing later.
    """

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    # Probes
    api_key: SecretStr = SecretStr("")

    # Database
    db_path: str = "noc.db"
    database_url: str = "sqlite:///cnoc.db"

    # Disk status limits
    warning_percent: int = 80
    critical_percent: int = 90
    offline_hours: int = 2

    # Slack
    slack_webhook_url: SecretStr = SecretStr("")

    # Microsoft login
    ms_tenant_id: str = ""
    ms_client_id: str = ""
    ms_client_secret: SecretStr = SecretStr("")
    ms_redirect_uri: str = "http://localhost:8000/auth/callback"

    # Login session
    session_secret: SecretStr = SecretStr("")
    session_hours: int = 8
    session_https_only: bool = True


settings = Settings()
