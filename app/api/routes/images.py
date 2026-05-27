import logging
import mimetypes
from pathlib import Path

from fastapi import APIRouter, File, UploadFile
from fastapi.responses import FileResponse, StreamingResponse

from app.config import settings
from app.exceptions import AppError, ImageValidationError, ProcessingError
from app.schemas.image import AssetLinks, build_asset_links
from app.services.auto_watermark import auto_remove_watermark
from app.services.files import resolve_storage_path
from app.services.validation import validate_image_stream

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/images", tags=["images"])


def _media_type(path) -> str:
    guessed, _ = mimetypes.guess_type(str(path))
    return guessed or "application/octet-stream"


def _links(folder: str, name: str) -> AssetLinks:
    return build_asset_links(folder, name)


@router.get(
    "/view/{folder}/{filename}",
    responses={404: {"description": "File not found"}},
)
async def view_image(folder: str, filename: str) -> FileResponse:
    """
    Return image bytes for browser display (`<img src="...">`).

    Prefer this over raw disk paths; filenames are validated to prevent traversal.
    """
    path = resolve_storage_path(folder, filename)
    return FileResponse(
        path,
        media_type=_media_type(path),
        headers={"Cache-Control": "private, max-age=3600"},
    )


@router.get(
    "/stream/{folder}/{filename}",
    responses={404: {"description": "File not found"}},
)
async def stream_image(folder: str, filename: str) -> FileResponse:
    """
    Stream the same image with inline disposition (download/preview clients).
    """
    path = resolve_storage_path(folder, filename)
    return FileResponse(
        path,
        media_type=_media_type(path),
        filename=filename,
        content_disposition_type="inline",
        headers={"Cache-Control": "private, max-age=3600"},
    )


def _validate_upload_filename(filename: str | None) -> str:
    if not filename:
        raise ImageValidationError("缺少文件名", code="MISSING_FILENAME")
    suffix = Path(filename).suffix.lower()
    if suffix not in settings.allowed_extensions:
        allowed = ", ".join(sorted(settings.allowed_extensions))
        raise ImageValidationError(
            f"不支持的文件扩展名「{suffix}」，允许：{allowed}",
            code="UNSUPPORTED_EXTENSION",
        )
    return suffix


@router.post(
    "/upload",
    responses={
        200: {"content": {"image/jpeg": {}}},
        400: {"description": "Invalid image"},
        422: {"description": "Processing failed"},
    },
)
async def upload_image(
    file: UploadFile = File(..., description="Image file (auto OCR watermark removal)"),
) -> StreamingResponse:
    """
    Upload an image, auto-detect text watermarks via EasyOCR, inpaint, and
    stream the repaired JPEG back to the client.
    """
    _validate_upload_filename(file.filename)
    content = await file.read()

    if not content:
        raise ImageValidationError("文件为空", code="EMPTY_FILE")
    if len(content) > settings.max_upload_bytes:
        raise AppError(
            f"文件超过 {settings.max_upload_size_mb} MB 大小限制",
            code="FILE_TOO_LARGE",
            status_code=413,
        )

    try:
        validate_image_stream(content, label="原图")
    except ImageValidationError:
        raise
    except Exception as exc:
        raise ImageValidationError(
            "图片已损坏或格式不受支持，请上传 JPG、PNG、WebP 等有效图片",
            code="CORRUPTED_IMAGE",
        ) from exc

    try:
        result_io = auto_remove_watermark(content)
    except ValueError as exc:
        msg = str(exc)
        if "Invalid" in msg or "corrupted" in msg.lower() or "Empty" in msg:
            raise ImageValidationError(
                "无法解析图片，请确认文件为有效的 JPG/PNG/WebP 格式",
                code="INVALID_IMAGE",
            ) from exc
        if "未检测到" in msg:
            raise ProcessingError(msg, code="NO_TEXT_DETECTED") from exc
        raise ProcessingError(msg, code="PROCESSING_FAILED") from exc
    except ImageValidationError:
        raise
    except ProcessingError:
        raise
    except Exception as exc:
        logger.exception("auto_remove_watermark failed")
        raise ProcessingError(
            "自动去水印处理失败，请稍后重试",
            code="INPAINT_FAILED",
        ) from exc

    return StreamingResponse(
        result_io,
        media_type="image/jpeg",
        headers={
            "Content-Disposition": 'inline; filename="result.jpg"',
            "Cache-Control": "no-store",
        },
    )
