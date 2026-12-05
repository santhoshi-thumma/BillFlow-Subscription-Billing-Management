from decimal import Decimal
from functools import lru_cache
from typing import Literal

from pydantic import Field
from pydantic_settings import (
    BaseSettings,
    SettingsConfigDict
)


class Settings(BaseSettings):

    APP_NAME: str = "Subscription Billing Management"

    APP_VERSION: str = "1.0.0"

    DATABASE_URL: str

    SECRET_KEY: str

    ALGORITHM: str = "HS256"

    ACCESS_TOKEN_EXPIRE_MINUTES: int = Field(
        default=30,
        gt=0
    )

    BILLING_SCHEDULER_ENABLED: bool = False

    BILLING_SCHEDULER_INTERVAL_MINUTES: int = Field(
        default=60,
        ge=1,
        le=1440
    )

    BILLING_SCHEDULER_TIMEZONE: Literal["UTC"] = "UTC"

    BILLING_DEFAULT_TAX_RATE: Decimal = Field(
        default=Decimal("18.00"),
        ge=0,
        le=100,
        max_digits=5,
        decimal_places=2
    )

    BILLING_SYSTEM_ACTOR: str = Field(
        default="system@billflow.local",
        min_length=1,
        max_length=255
    )


    # ==========================================
    # ENVIRONMENT CONFIGURATION
    # ==========================================

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore"
    )


@lru_cache
def get_settings() -> Settings:

    return Settings()


settings = get_settings()
