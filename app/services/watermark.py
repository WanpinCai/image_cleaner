"""Watermark removal via OpenCV inpainting."""

from __future__ import annotations

from enum import Enum
from pathlib import Path
from typing import Literal, Union

import cv2
import numpy as np

PathLike = Union[str, Path]


class InpaintMethod(str, Enum):
    TELEA = "telea"  # Fast; good for thin text / small marks
    NS = "ns"  # Navier-Stokes; smoother on larger regions


def _read_image(path: PathLike) -> np.ndarray:
    image = cv2.imread(str(path), cv2.IMREAD_COLOR)
    if image is None:
        raise FileNotFoundError(f"Cannot read image: {path}")
    return image


def _read_mask(path: PathLike, target_hw: tuple[int, int]) -> np.ndarray:
    """
    Load mask and normalize to uint8 binary (255 = repair, 0 = keep).

    Supports grayscale, BGR, and RGBA masks. Non-zero pixels are treated
  as the region to inpaint after thresholding.
    """
    raw = cv2.imread(str(path), cv2.IMREAD_UNCHANGED)
    if raw is None:
        raise FileNotFoundError(f"Cannot read mask: {path}")

    if raw.ndim == 3 and raw.shape[2] == 4:
        # Prefer alpha when present (common export from editors)
        gray = raw[:, :, 3]
    elif raw.ndim == 3:
        gray = cv2.cvtColor(raw, cv2.COLOR_BGR2GRAY)
    else:
        gray = raw

    h, w = target_hw
    if gray.shape[:2] != (h, w):
        gray = cv2.resize(gray, (w, h), interpolation=cv2.INTER_NEAREST)

    # Otsu handles both "white on black" and soft anti-aliased edges
    if gray.max() == gray.min():
        _, binary = cv2.threshold(gray, 127, 255, cv2.THRESH_BINARY)
    else:
        _, binary = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)

    return binary


def _refine_mask(mask: np.ndarray, dilate_px: int, blur_sigma: float) -> np.ndarray:
    """Expand mask slightly and soften edges for cleaner inpaint boundaries."""
    refined = mask.copy()
    if dilate_px > 0:
        k = dilate_px * 2 + 1
        kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (k, k))
        refined = cv2.dilate(refined, kernel, iterations=1)
    if blur_sigma > 0:
        refined = cv2.GaussianBlur(refined, (0, 0), blur_sigma)
        _, refined = cv2.threshold(refined, 127, 255, cv2.THRESH_BINARY)
    return refined


def _inpaint_flag(method: InpaintMethod | str) -> int:
    key = method.value if isinstance(method, InpaintMethod) else str(method).lower()
    if key == InpaintMethod.TELEA.value:
        return cv2.INPAINT_TELEA
    if key == InpaintMethod.NS.value:
        return cv2.INPAINT_NS
    raise ValueError(f"Unknown inpaint method: {method!r}. Use 'telea' or 'ns'.")


def remove_watermark(
    image_path: PathLike,
    mask_path: PathLike,
    output_path: PathLike | None = None,
    *,
    method: Literal["telea", "ns"] | InpaintMethod = InpaintMethod.NS,
    inpaint_radius: float = 5.0,
    dilate_px: int = 2,
    blur_sigma: float = 1.0,
    post_bilateral: bool = True,
) -> np.ndarray:
    """
    Remove watermark regions using cv2.inpaint.

    Args:
        image_path: Source image (BGR).
        mask_path: Mask image; white/non-zero pixels mark areas to repair.
        output_path: If set, write result as PNG/JPEG here.
        method: 'telea' (Alexandru Telea) or 'ns' (Navier-Stokes). NS is
            usually smoother on larger watermarks.
        inpaint_radius: Neighborhood radius for inpainting (pixels). Increase
            for wider watermarks (typical range 3–15).
        dilate_px: Expand mask by this many pixels to cover halos/edges.
        blur_sigma: Gaussian sigma before re-thresholding the mask (0 to skip).
        post_bilateral: Apply edge-preserving smoothing only inside the mask.

    Returns:
        Inpainted BGR image as numpy array (uint8).
    """
    image = _read_image(image_path)
    h, w = image.shape[:2]
    mask = _read_mask(mask_path, (h, w))
    mask = _refine_mask(mask, dilate_px=dilate_px, blur_sigma=blur_sigma)

    if not np.any(mask):
        raise ValueError("Mask has no repair region (all zeros).")

    flag = _inpaint_flag(method)
    radius = max(1.0, float(inpaint_radius))
    result = cv2.inpaint(image, mask, radius, flag)

    if post_bilateral:
        # Blend smoothed inpaint only where we edited (avoids global blur)
        smooth = cv2.bilateralFilter(result, d=9, sigmaColor=75, sigmaSpace=75)
        m = (mask > 0).astype(np.float32)[..., np.newaxis]
        result = (result * (1 - m) + smooth * m).astype(np.uint8)

    if output_path is not None:
        out = Path(output_path)
        out.parent.mkdir(parents=True, exist_ok=True)
        if not cv2.imwrite(str(out), result):
            raise OSError(f"Failed to write output: {out}")

    return result
