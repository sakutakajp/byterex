from pathlib import Path
from typing import Annotated

from pydantic import Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="BYTEREX_", str_strip_whitespace=True)

    so101_enabled: bool = False
    so101_port: str | None = None
    so101_id: str = Field(default="byterex_follower_arm", pattern=r"^[A-Za-z0-9_-]+$")
    so101_calibration_dir: Path | None = None
    poll_interval_seconds: Annotated[float, Field(gt=0, allow_inf_nan=False)] = 0.25
    stale_after_seconds: Annotated[float, Field(gt=0, allow_inf_nan=False)] = 2.0

    @model_validator(mode="after")
    def validate_settings(self) -> "Settings":
        if self.so101_enabled and not self.so101_port:
            raise ValueError("BYTEREX_SO101_PORT is required when SO-101 is enabled")
        if self.stale_after_seconds <= self.poll_interval_seconds:
            raise ValueError("BYTEREX_STALE_AFTER_SECONDS must exceed BYTEREX_POLL_INTERVAL_SECONDS")
        return self
