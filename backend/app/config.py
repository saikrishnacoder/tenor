from functools import lru_cache
from pathlib import Path
from typing import Annotated

from pydantic import Field, SecretStr, ValidationError, field_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=Path(__file__).resolve().parents[1] / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
        hide_input_in_errors=True,
    )

    database_url: str = Field(validation_alias="DATABASE_URL", repr=False)
    jwt_secret: SecretStr = Field(validation_alias="JWT_SECRET")
    jwt_expire_minutes: int = Field(default=480, gt=0, validation_alias="JWT_EXPIRE_MINUTES")
    llm_provider: str = Field(default="anthropic", validation_alias="LLM_PROVIDER")
    llm_api_key: SecretStr | None = Field(default=None, validation_alias="LLM_API_KEY")
    llm_model: str | None = Field(default=None, validation_alias="LLM_MODEL")
    llm_timeout_seconds: int = Field(default=60, gt=0, validation_alias="LLM_TIMEOUT_SECONDS")
    ai_enabled: bool = Field(default=True, validation_alias="AI_ENABLED")
    cors_origins: Annotated[list[str], NoDecode] = Field(
        default_factory=lambda: ["http://localhost:5173"],
        validation_alias="CORS_ORIGINS",
    )

    @field_validator("database_url", "jwt_secret", mode="before")
    @classmethod
    def reject_blank_values(cls, value: object) -> object:
        if isinstance(value, str) and not value.strip():
            raise ValueError("This setting cannot be blank.")
        return value

    @field_validator("llm_api_key", "llm_model", mode="before")
    @classmethod
    def empty_optional_value(cls, value: object) -> object:
        if isinstance(value, str) and not value.strip():
            return None
        return value

    @field_validator("cors_origins", mode="before")
    @classmethod
    def split_origins(cls, value: object) -> object:
        if isinstance(value, str):
            origins = [item.strip() for item in value.split(",")]
            return [origin for origin in origins if origin]
        return value


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    try:
        return Settings()
    except ValidationError as error:
        problems = "\n".join(
            f"{issue['loc'][0]}: {issue['msg']}" for issue in error.errors(include_input=False)
        )
        raise RuntimeError(
            f"Check these settings in backend/.env or the process environment.\n{problems}"
        ) from None
