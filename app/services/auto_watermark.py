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
DEFAULT_MIN_CONFIDENCE = 0.18
DEFAULT_DILATE_PX = 8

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


def _enhance_contrast(image: np.ndarray) -> np.ndarray:
    """Improve faint or semi-transparent text before OCR."""
    lab = cv2.cvtColor(image, cv2.COLOR_BGR2LAB)
    l_channel, a_channel, b_channel = cv2.split(lab)
    clahe = cv2.createCLAHE(clipLimit=2.5, tileGridSize=(8, 8))
    enhanced_l = clahe.apply(l_channel)
    enhanced = cv2.merge((enhanced_l, a_channel, b_channel))
    return cv2.cvtColor(enhanced, cv2.COLOR_LAB2BGR)


def _sharpen(image: np.ndarray) -> np.ndarray:
    blurred = cv2.GaussianBlur(image, (0, 0), 1.0)
    return cv2.addWeighted(image, 1.65, blurred, -0.65, 0)


def _ocr_variants(image: np.ndarray) -> list[tuple[str, np.ndarray, float]]:
    """
    Return image variants for OCR with their coordinate scale.

    scale means coordinates from the variant should be divided by this value
    to map back to the original image.
    """
    variants: list[tuple[str, np.ndarray, float]] = [("original", image, 1.0)]
    enhanced = _enhance_contrast(image)
    variants.append(("contrast", enhanced, 1.0))
    variants.append(("sharpen", _sharpen(enhanced), 1.0))

    h, w = image.shape[:2]
    max_side = max(h, w)
    if max_side < 1600:
        scale = min(2.0, 1600 / max_side)
        upscaled = cv2.resize(
            enhanced,
            None,
            fx=scale,
            fy=scale,
            interpolation=cv2.INTER_CUBIC,
        )
        variants.append(("upscaled", upscaled, scale))
    return variants


def _bbox_to_points(bbox, *, scale: float = 1.0) -> np.ndarray:
    points = np.array(bbox, dtype=np.float32) / float(scale)
    return np.rint(points).astype(np.int32).reshape((-1, 1, 2))


def _looks_like_text(text: str, confidence: float, min_confidence: float) -> bool:
    stripped = "".join(ch for ch in text if not ch.isspace())
    if not stripped:
        return False
    if confidence >= min_confidence:
        return True
    ascii_letters = sum(ch.isascii() and ch.isalpha() for ch in stripped)
    # Faint English watermarks often score low even when the box is useful.
    return ascii_letters >= 3 and confidence >= 0.08


def _fill_detection_mask(
    mask: np.ndarray,
    bbox,
    *,
    scale: float,
    confidence: float,
    text: str,
    min_confidence: float,
) -> bool:
    if not _looks_like_text(text, confidence, min_confidence):
        return False

    points = _bbox_to_points(bbox, scale=scale)
    area = abs(cv2.contourArea(points))
    image_area = mask.shape[0] * mask.shape[1]
    if area < 16 or area > image_area * 0.45:
        return False

    cv2.fillPoly(mask, [points], 255)
    return True


def _fallback_textlike_mask(image: np.ndarray) -> np.ndarray:
    """
    Conservative fallback for very faint text when OCR returns no boxes.

    It looks for small high-frequency bright/dark strokes. This only runs when
    OCR fails, so it favors recall without touching the normal path.
    """
    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    gray = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8)).apply(gray)
    kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (23, 23))
    bright = cv2.morphologyEx(gray, cv2.MORPH_TOPHAT, kernel)
    dark = cv2.morphologyEx(gray, cv2.MORPH_BLACKHAT, kernel)
    response = cv2.max(bright, dark)
    response = cv2.GaussianBlur(response, (3, 3), 0)

    _, binary = cv2.threshold(
        response,
        0,
        255,
        cv2.THRESH_BINARY + cv2.THRESH_OTSU,
    )
    binary = cv2.morphologyEx(
        binary,
        cv2.MORPH_CLOSE,
        cv2.getStructuringElement(cv2.MORPH_RECT, (5, 3)),
        iterations=1,
    )

    h, w = binary.shape[:2]
    image_area = h * w
    filtered = np.zeros_like(binary)
    kept_components = 0
    num_labels, labels, stats, _ = cv2.connectedComponentsWithStats(binary)
    for label in range(1, num_labels):
        x, y, bw, bh, area = stats[label]
        if area < 12 or area > image_area * 0.08:
            continue
        if bw < 3 or bh < 3:
            continue
        if bw / max(bh, 1) > 80 or bh / max(bw, 1) > 20:
            continue
        filtered[labels == label] = 255
        kept_components += 1

    coverage = np.count_nonzero(filtered) / max(image_area, 1)
    if kept_components < 4 or coverage < 0.0003 or coverage > 0.035:
        return np.zeros_like(binary)

    return filtered


def create_mask_from_image(
    image: np.ndarray,
    *,
    min_confidence: float = DEFAULT_MIN_CONFIDENCE,
    dilate_px: int = DEFAULT_DILATE_PX,
) -> np.ndarray:
    """
    Build an inpaint mask from OCR text regions on an in-memory BGR image.

    Returns:
        Single-channel uint8 mask (H, W); white = regions to inpaint.
    """
    h, w = image.shape[:2]
    mask = np.zeros((h, w), dtype=np.uint8)
    fallback_used = False

    reader = get_ocr_reader()
    accepted = 0
    for variant_name, variant, scale in _ocr_variants(image):
        detections = reader.readtext(
            variant,
            paragraph=False,
            contrast_ths=0.05,
            adjust_contrast=0.7,
            text_threshold=0.45,
            low_text=0.25,
            link_threshold=0.25,
            canvas_size=2560,
            mag_ratio=1.5,
        )
        for bbox, text, confidence in detections:
            if _fill_detection_mask(
                mask,
                bbox,
                scale=scale,
                confidence=float(confidence),
                text=str(text),
                min_confidence=min_confidence,
            ):
                accepted += 1
                logger.debug(
                    "Accepted OCR detection variant=%s text=%r confidence=%.3f",
                    variant_name,
                    text,
                    confidence,
                )

    if not np.any(mask):
        fallback = _fallback_textlike_mask(image)
        if np.any(fallback):
            logger.warning("No OCR text detected; using textlike fallback mask")
            mask = fallback
            fallback_used = True
        else:
            logger.warning("No text detected (mask is empty)")
            return mask

    if dilate_px > 0:
        effective_dilate = min(dilate_px, 3) if fallback_used else dilate_px
        k = effective_dilate * 2 + 1
        kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (k, k))
        mask = cv2.dilate(mask, kernel, iterations=1)

    logger.info("Watermark mask ready: detections=%s pixels=%s", accepted, int(np.count_nonzero(mask)))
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
    min_confidence: float = DEFAULT_MIN_CONFIDENCE,
    dilate_px: int = DEFAULT_DILATE_PX,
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
