import mimetypes
import uuid
from datetime import datetime

from fastapi import APIRouter, File, UploadFile
from fastapi.responses import FileResponse

from app.config import settings
from app.exceptions import ProcessingError
from app.schemas.image import (
    AssetLinks,
    ImageUploadResponse,
    ImageUploadResult,
    build_asset_links,
)
from app.services.files import resolve_storage_path
from app.services.storage import save_mask_upload, save_upload
from app.services.watermark import remove_watermark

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


@router.post("/upload", response_model=ImageUploadResponse)
async def upload_image(
    file: UploadFile = File(..., description="Image file to process"),
    mask: UploadFile | None = File(
        None, description="Mask image (white = watermark region)"
    ),
) -> ImageUploadResponse:
    """
    Upload image (and optional mask). When mask is present, inpaint and return
    view/stream links for before & after comparison on the frontend.
    """
    uploaded = await save_upload(file, label="原图")
    original_links = _links("uploads", uploaded.stored_name)

    if mask is None:
        return ImageUploadResponse(
            message="上传成功；请同时提供掩膜以进行去水印处理",
            file=uploaded,
            original=original_links,
            original_url=original_links.view,
        )

    mask_saved = await save_mask_upload(mask)
    output_name = f"{uuid.uuid4().hex}.jpg"
    output_path = settings.output_dir.resolve() / output_name

    try:
        remove_watermark(uploaded.path, mask_saved.path, output_path=output_path)
    except FileNotFoundError as exc:
        raise ProcessingError(
            "处理失败：找不到已上传的图片或掩膜文件",
            code="FILE_NOT_FOUND",
        ) from exc
    except ValueError as exc:
        raise ProcessingError(str(exc), code="INVALID_MASK") from exc
    except Exception as exc:
        raise ProcessingError(
            "去水印处理失败，请检查掩膜是否覆盖水印区域后重试",
            code="INPAINT_FAILED",
        ) from exc

    if not output_path.is_file() or output_path.stat().st_size == 0:
        raise ProcessingError("处理未生成有效结果图片", code="EMPTY_RESULT")

    result_meta = ImageUploadResult(
        filename=output_name,
        stored_name=output_name,
        content_type="image/jpeg",
        size_bytes=output_path.stat().st_size,
        path=str(output_path),
        uploaded_at=datetime.utcnow(),
    )
    processed_links = _links("outputs", output_name)

    return ImageUploadResponse(
        message="上传并完成去水印处理",
        file=uploaded,
        mask=mask_saved,
        result=result_meta,
        original=original_links,
        processed=processed_links,
        original_url=original_links.view,
        result_url=processed_links.view,
    )
