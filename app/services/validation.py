"""Validate uploaded image bytes before persistence."""

from __future__ import annotations

import io
from typing import BinaryIO

from PIL import Image, UnidentifiedImageError

from app.exceptions import ImageValidationError

# Pillow formats we accept for decode
_ALLOWED_FORMATS = {"JPEG", "PNG", "WEBP", "BMP", "GIF"}


def validate_image_stream(
    source: BinaryIO | bytes,
    *,
    label: str = "文件",
) -> tuple[int, int, str]:
    """
    Verify image integrity and return (width, height, format).

    Raises ImageValidationError with a user-facing message.
    """
    if isinstance(source, bytes):
        data = source
    else:
        data = source.read()

    if not data:
        raise ImageValidationError(
            f"{label}为空，请重新选择图片",
            code="EMPTY_FILE",
        )

    # Pass 1: structural check (verify)
    try:
        with Image.open(io.BytesIO(data)) as img:
            img.verify()
    except UnidentifiedImageError:
        raise ImageValidationError(
            f"{label}不是有效的图片格式（请上传 JPG、PNG、WebP 等）",
            code="NOT_AN_IMAGE",
        )
    except ImageValidationError:
        raise
    except Exception as exc:
        raise ImageValidationError(
            f"{label}已损坏或无法识别，请换一张图片后重试",
            code="CORRUPTED_IMAGE",
        ) from exc

    # Pass 2: full decode (catches truncated/corrupt payloads)
    try:
        with Image.open(io.BytesIO(data)) as img:
            img.load()
            fmt = (img.format or "").upper()
            if fmt not in _ALLOWED_FORMATS:
                raise ImageValidationError(
                    f"{label}格式不受支持（{fmt or '未知'}），"
                    f"请使用 JPG、PNG、WebP、BMP",
                    code="UNSUPPORTED_FORMAT",
                )
            width, height = img.size
            if width < 1 or height < 1:
                raise ImageValidationError(
                    f"{label}尺寸无效",
                    code="INVALID_DIMENSIONS",
                )
            return width, height, fmt
    except ImageValidationError:
        raise
    except Exception as exc:
        raise ImageValidationError(
            f"{label}已损坏，解码失败，请确认文件完整后重试",
            code="CORRUPTED_IMAGE",
        ) from exc
