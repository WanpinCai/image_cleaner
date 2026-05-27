from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "Image Cleaner"
    debug: bool = False

    upload_dir: Path = Field(default=Path("uploads"))
    output_dir: Path = Field(default=Path("outputs"))

    max_upload_size_mb: int = Field(default=10, ge=1, le=100)
    file_url_ttl_hours: int = Field(
        default=24,
        ge=0,
        description="Advisory URL lifetime returned to clients (0 = no expiry hint)",
    )
    allowed_extensions: set[str] = Field(
        default_factory=lambda: {".jpg", ".jpeg", ".png", ".webp", ".bmp"}
    )

    @property
    def max_upload_bytes(self) -> int:
        return self.max_upload_size_mb * 1024 * 1024


settings = Settings()
