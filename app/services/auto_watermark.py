"""Automatic watermark detection via EasyOCR (Chinese + English)."""

from __future__ import annotations

import logging
from functools import lru_cache
from io import BytesIO
from pathlib import Path
from typing import TYPE_CHECKING, BinaryIO, Union

import cv2
import numpy as np

if TYPE_CHECKING:
    import easyocr

PathLike = Union[str, Path]
ImageStream = bytes | BinaryIO

logger = logging.getLogger(__name__)

DEFAULT_INPAINT_RADIUS = 3.0
DEFAULT_OUTPUT_FORMAT = ".jpg"

# ch_sim = Simplified Chinese, en = English
OCR_LANGUAGES: list[str] = ["ch_sim", "en"]


@lru_cache(maxsize=1)
def get_ocr_reader() -> "easyocr.Reader":
    """
    Return a process-wide EasyOCR Reader.

    Models are downloaded on first use (~100MB+). Uses CPU by default;
    set gpu=True if CUDA is available.
    """
    import easyocr

    logger.info("Loading EasyOCR Reader: %s", OCR_LANGUAGES)
    reader = easyocr.Reader(OCR_LANGUAGES, gpu=False)
    logger.info("EasyOCR Reader ready")
    return reader


def init_ocr_reader() -> "easyocr.Reader":
    """Eagerly load the Reader (call from FastAPI lifespan to avoid first-request delay)."""
    return get_ocr_reader()


def _read_stream_bytes(image_stream: ImageStream) -> bytes:
    if isinstance(image_stream, bytes):
        return image_stream
    data = image_stream.read()
    if hasattr(image_stream, "seek"):
        image_stream.seek(0)
    return data


def decode_image_stream(image_stream: ImageStream) -> np.ndarray:
    """Decode uploaded bytes / file-like stream to a BGR image."""
    data = _read_stream_bytes(image_stream)
    if not data:
        raise ValueError("Empty image stream")

    buffer = np.frombuffer(data, dtype=np.uint8)
    image = cv2.imdecode(buffer, cv2.IMREAD_COLOR)
    if image is None:
        raise ValueError("Invalid or corrupted image data")
    return image


def encode_image_to_bytesio(
    image: np.ndarray,
    *,
    fmt: str = DEFAULT_OUTPUT_FORMAT,
) -> BytesIO:
    """Encode a BGR image to an in-memory byte stream (JPEG/PNG)."""
    success, encoded = cv2.imencode(fmt, image)
    if not success:
        raise OSError(f"Failed to encode image as {fmt}")

    out = BytesIO(encoded.tobytes())
    out.seek(0)
    return out


def create_mask_from_image(
    image: np.ndarray,
    *,
    min_confidence: float = 0.3,
    dilate_px: int = 4,
) -> np.ndarray:
    """
    Build an inpaint mask from OCR text regions on an in-memory BGR image.

    Returns:
        Single-channel uint8 mask (H, W); white = regions to inpaint.
    """
    h, w = image.shape[:2]
    mask = np.zeros((h, w), dtype=np.uint8)

    reader = get_ocr_reader()
    detections = reader.readtext(image)

    for bbox, _text, confidence in detections:
        if confidence < min_confidence:
            continue
        points = np.array(bbox, dtype=np.int32).reshape((-1, 1, 2))
        cv2.fillPoly(mask, [points], 255)

    if not np.any(mask):
        logger.warning("No text detected (mask is empty)")
        return mask

    if dilate_px > 0:
        k = dilate_px * 2 + 1
        kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (k, k))
        mask = cv2.dilate(mask, kernel, iterations=1)

    return mask


def create_mask_from_text(
    image_path: PathLike,
    *,
    min_confidence: float = 0.3,
    dilate_px: int = 4,
) -> np.ndarray:
    """
    Build an inpaint mask from OCR text regions on an image file.

    See create_mask_from_image for parameter details.
    """
    path = Path(image_path)
    image = cv2.imread(str(path), cv2.IMREAD_COLOR)
    if image is None:
        raise FileNotFoundError(f"Cannot read image: {path}")

    mask = create_mask_from_image(
        image,
        min_confidence=min_confidence,
        dilate_px=dilate_px,
    )
    if not np.any(mask):
        logger.warning("No text detected in %s", path.name)
    return mask


def auto_remove_watermark(
    image_stream: ImageStream,
    *,
    min_confidence: float = 0.3,
    dilate_px: int = 4,
    inpaint_radius: float = DEFAULT_INPAINT_RADIUS,
    output_format: str = DEFAULT_OUTPUT_FORMAT,
) -> BytesIO:
    """
    Auto-detect text watermarks, inpaint, and return the result as BytesIO.

    Pipeline:
      1. Decode upload stream → BGR image
      2. create_mask_from_image (EasyOCR + dilation)
      3. cv2.inpaint with INPAINT_TELEA (better for thin text)
      4. Encode to JPEG/PNG bytes for FastAPI StreamingResponse / Response

    Args:
        image_stream: Raw bytes or file-like object from UploadFile.read().
        min_confidence: OCR confidence threshold.
        dilate_px: Extra mask expansion in pixels.
        inpaint_radius: Inpaint neighborhood radius (smaller = less blur).
        output_format: '.jpg' or '.png' for cv2.imencode.

    Returns:
        BytesIO positioned at start, ready for Response(content=...).
    """
    image = decode_image_stream(image_stream)
    mask = create_mask_from_image(
        image,
        min_confidence=min_confidence,
        dilate_px=dilate_px,
    )

    if not np.any(mask):
        raise ValueError(
            "未检测到可去除的文字水印，请换一张图片或改用手动掩膜"
        )

    radius = max(1.0, float(inpaint_radius))
    result = cv2.inpaint(image, mask, radius, cv2.INPAINT_TELEA)

    return encode_image_to_bytesio(result, fmt=output_format)
