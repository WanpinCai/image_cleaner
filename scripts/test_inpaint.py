#!/usr/bin/env python3
"""
Generate a synthetic watermarked image + mask, run remove_watermark, save comparison.

Usage (from project root):
    python scripts/test_inpaint.py
    python scripts/test_inpaint.py --image path/to/photo.jpg --mask path/to/mask.png
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import cv2
import numpy as np

# Allow running without installing the package
ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.services.watermark import InpaintMethod, remove_watermark  # noqa: E402

SAMPLES = ROOT / "samples"
DEFAULT_IMAGE = SAMPLES / "test_image.jpg"
DEFAULT_MASK = SAMPLES / "test_mask.png"
DEFAULT_OUTPUT = SAMPLES / "test_result.jpg"
DEFAULT_COMPARE = SAMPLES / "test_compare.jpg"


def create_synthetic_sample(image_path: Path, mask_path: Path) -> None:
    """Build a gradient image with a text watermark and a matching binary mask."""
    w, h = 640, 480
    x = np.linspace(0, 255, w, dtype=np.uint8)
    y = np.linspace(0, 255, h, dtype=np.uint8)
    xv, yv = np.meshgrid(x, y)
    hsv = np.zeros((h, w, 3), dtype=np.uint8)
    hsv[..., 0] = xv
    hsv[..., 1] = 255
    hsv[..., 2] = yv
    image = cv2.cvtColor(hsv, cv2.COLOR_HSV2BGR)

    # Semi-transparent watermark bar
    overlay = image.copy()
    cv2.rectangle(overlay, (120, 200), (520, 280), (40, 40, 220), -1)
    cv2.putText(
        overlay,
        "SAMPLE WATERMARK",
        (140, 250),
        cv2.FONT_HERSHEY_SIMPLEX,
        1.0,
        (255, 255, 255),
        2,
        cv2.LINE_AA,
    )
    image = cv2.addWeighted(overlay, 0.55, image, 0.45, 0)

    # Mask: same region (white = inpaint)
    mask = np.zeros((h, w), dtype=np.uint8)
    cv2.rectangle(mask, (115, 195), (525, 285), 255, -1)
    cv2.putText(
        mask,
        "SAMPLE WATERMARK",
        (135, 255),
        cv2.FONT_HERSHEY_SIMPLEX,
        1.0,
        255,
        4,
        cv2.LINE_AA,
    )

    image_path.parent.mkdir(parents=True, exist_ok=True)
    cv2.imwrite(str(image_path), image)
    cv2.imwrite(str(mask_path), mask)
    print(f"Created sample image: {image_path}")
    print(f"Created sample mask:  {mask_path}")


def save_side_by_side(
    original_path: Path,
    result: np.ndarray,
    mask_path: Path,
    out_path: Path,
) -> None:
    original = cv2.imread(str(original_path))
    mask = cv2.imread(str(mask_path), cv2.IMREAD_GRAYSCALE)
    if original is None or mask is None:
        return
    if mask.shape[:2] != original.shape[:2]:
        mask = cv2.resize(mask, (original.shape[1], original.shape[0]))
    mask_vis = cv2.cvtColor(mask, cv2.COLOR_GRAY2BGR)
    panel = np.hstack([original, mask_vis, result])
    cv2.imwrite(str(out_path), panel)
    print(f"Comparison (original | mask | result): {out_path}")


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Test cv2.inpaint watermark removal")
    p.add_argument("--image", type=Path, default=DEFAULT_IMAGE, help="Input image")
    p.add_argument("--mask", type=Path, default=DEFAULT_MASK, help="Inpaint mask")
    p.add_argument("--output", type=Path, default=DEFAULT_OUTPUT, help="Restored image")
    p.add_argument(
        "--compare",
        type=Path,
        default=DEFAULT_COMPARE,
        help="Side-by-side preview path",
    )
    p.add_argument(
        "--method",
        choices=["telea", "ns"],
        default="ns",
        help="Inpaint algorithm (default: ns)",
    )
    p.add_argument("--radius", type=float, default=7.0, help="inpaintRadius")
    p.add_argument("--no-synthetic", action="store_true", help="Do not generate samples")
    return p.parse_args()


def main() -> None:
    args = parse_args()

    if not args.no_synthetic and (not args.image.exists() or not args.mask.exists()):
        create_synthetic_sample(args.image, args.mask)

    if not args.image.exists() or not args.mask.exists():
        print("Missing --image or --mask. Provide paths or omit --no-synthetic.")
        sys.exit(1)

    method = InpaintMethod.TELEA if args.method == "telea" else InpaintMethod.NS
    print(f"Running inpaint: method={method.value}, radius={args.radius}")

    result = remove_watermark(
        args.image,
        args.mask,
        output_path=args.output,
        method=method,
        inpaint_radius=args.radius,
        dilate_px=2,
        blur_sigma=1.0,
        post_bilateral=True,
    )

    print(f"Result saved: {args.output}  shape={result.shape}")
    save_side_by_side(args.image, result, args.mask, args.compare)


if __name__ == "__main__":
    main()
