from decimal import Decimal
from functools import lru_cache
from typing import Literal

from pydantic import Field, SecretStr, field_validator
from pydantic_settings import (
    BaseSettings,
    SettingsConfigDict
)


class Settings(BaseSettings):

    # ==========================================
    # APPLICATION CONFIGURATION
    # ==========================================

    APP_NAME: str = "Subscription Billing Management"

    APP_VERSION: str = "1.0.0"

    # ==========================================
    # DATABASE CONFIGURATION
    # ==========================================

    DATABASE_URL: str

    # ==========================================
    # JWT AUTHENTICATION CONFIGURATION
    # ==========================================

    SECRET_KEY: str

    ALGORITHM: str = "HS256"

    ACCESS_TOKEN_EXPIRE_MINUTES: int = Field(
        default=30,
        gt=0
    )

    # ==========================================
    # AUTOMATIC BILLING CONFIGURATION
    # ==========================================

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
    # PAYMENT WEBHOOK CONFIGURATION
    # ==========================================

    PAYMENT_WEBHOOK_SECRET: SecretStr

    PAYMENT_WEBHOOK_TOLERANCE_SECONDS: int = Field(
        default=300,
        ge=30,
        le=900
    )

    # ==========================================
    # WEBHOOK SECRET VALIDATION
    # ==========================================

    @field_validator("PAYMENT_WEBHOOK_SECRET")
    @classmethod
    def validate_webhook_secret(
        cls,
        value: SecretStr
    ) -> SecretStr:

        secret = value.get_secret_value()

        if len(secret) != 64:
            raise ValueError(
                "Payment webhook secret must contain "
                "64 hexadecimal characters"
            )

        if any(
            character not in "0123456789abcdefABCDEF"
            for character in secret
        ):
            raise ValueError(
                "Payment webhook secret must be "
                "a valid hexadecimal string"
            )

        return value

    # ==========================================
    # ENVIRONMENT CONFIGURATION
    # ==========================================

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        hide_input_in_errors=True
    )


@lru_cache
def get_settings() -> Settings:

    return Settings()


settings = get_settings()