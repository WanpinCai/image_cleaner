from datetime import datetime, timedelta

from pydantic import BaseModel, Field

from app.config import settings


class ImageUploadResult(BaseModel):
    """Metadata for a single stored upload."""

    filename: str
    stored_name: str
    content_type: str | None
    size_bytes: int
    path: str
    uploaded_at: datetime = Field(default_factory=datetime.utcnow)


class AssetLinks(BaseModel):
    """Temporary access URLs for browser display (via API, not raw disk path)."""

    view: str = Field(..., description="GET — suitable for <img src>")
    stream: str = Field(..., description="GET — same bytes, Content-Disposition inline")
    expires_at: datetime | None = Field(
        None, description="Advisory expiry; files may be cleaned after this time"
    )


class ImageUploadResponse(BaseModel):
    """API response after upload and optional inpaint."""

    message: str = "Upload successful"
    file: ImageUploadResult
    mask: ImageUploadResult | None = None
    result: ImageUploadResult | None = None
    original: AssetLinks | None = None
    processed: AssetLinks | None = None

    # Deprecated aliases kept for backward compatibility
    original_url: str | None = None
    result_url: str | None = None


def build_asset_links(folder: str, stored_name: str) -> AssetLinks:
    from app.services.files import stream_url, view_url

    ttl = settings.file_url_ttl_hours
    expires = (
        datetime.utcnow() + timedelta(hours=ttl) if ttl > 0 else None
    )
    view = view_url(folder, stored_name)
    stream = stream_url(folder, stored_name)
    return AssetLinks(view=view, stream=stream, expires_at=expires)
