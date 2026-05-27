import uuid
from pathlib import Path

from fastapi import UploadFile

from app.config import settings
from app.exceptions import AppError, ImageValidationError
from app.schemas.image import ImageUploadResult
from app.services.validation import validate_image_stream


def _ensure_dir(path: Path) -> None:
    path.mkdir(parents=True, exist_ok=True)


def _validate_extension(filename: str) -> str:
    suffix = Path(filename).suffix.lower()
    if suffix not in settings.allowed_extensions:
        allowed = ", ".join(sorted(settings.allowed_extensions))
        raise ImageValidationError(
            f"不支持的文件扩展名「{suffix}」，允许：{allowed}",
            code="UNSUPPORTED_EXTENSION",
        )
    return suffix


async def save_upload(
    file: UploadFile,
    *,
    label: str = "图片",
) -> ImageUploadResult:
    """Validate, verify integrity, and persist an uploaded image."""
    if not file.filename:
        raise ImageValidationError("缺少文件名", code="MISSING_FILENAME")

    suffix = _validate_extension(file.filename)
    content = await file.read()

    if len(content) > settings.max_upload_bytes:
        raise AppError(
            f"文件超过 {settings.max_upload_size_mb} MB 大小限制",
            code="FILE_TOO_LARGE",
            status_code=413,
        )

    validate_image_stream(content, label=label)

    upload_dir = settings.upload_dir.resolve()
    _ensure_dir(upload_dir)

    stored_name = f"{uuid.uuid4().hex}{suffix}"
    dest = upload_dir / stored_name
    dest.write_bytes(content)

    return ImageUploadResult(
        filename=file.filename,
        stored_name=stored_name,
        content_type=file.content_type,
        size_bytes=len(content),
        path=str(dest),
    )


async def save_mask_upload(file: UploadFile) -> ImageUploadResult:
    """Save mask to uploads dir (same validation as images)."""
    return await save_upload(file, label="掩膜")
