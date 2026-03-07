from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "Solar AI Receptionist"
    database_url: str = Field(default="sqlite:///./solar_ai.db")
    company_name: str = Field(default="Your Solar Company")
    support_email: str = Field(default="support@example.com")
    support_phone: str = Field(default="(555) 555-5555")
    scheduler_poll_seconds: int = Field(default=60)
    serviceable_utilities: str = Field(
        default="Southern California Edison,San Diego Gas & Electric,Pacific Gas and Electric,Los Angeles Department of Water and Power"
    )
    enable_console_notifications: bool = Field(default=True)

    # Optional real providers
    twilio_account_sid: str | None = None
    twilio_auth_token: str | None = None
    twilio_from_number: str | None = None
    smtp_host: str | None = None
    smtp_port: int = 587
    smtp_username: str | None = None
    smtp_password: str | None = None
    smtp_from_email: str | None = None

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    @property
    def serviceable_utility_list(self) -> list[str]:
        return [x.strip().lower() for x in self.serviceable_utilities.split(",") if x.strip()]


settings = Settings()
