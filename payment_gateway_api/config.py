from pydantic import HttpUrl, PositiveFloat
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Configuration read from environment variables, e.g. BANK_BASE_URL.

    Raises:
        pydantic.ValidationError: a required variable is missing or invalid, so
            the application refuses to start.
    """

    model_config = SettingsConfigDict(frozen=True)

    bank_base_url: HttpUrl
    bank_timeout_seconds: PositiveFloat = 5.0
