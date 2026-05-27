#!/usr/bin/env python3
"""Quick checks for upload validation and error JSON shape."""

import io
import sys
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from fastapi.testclient import TestClient
from PIL import Image

from app.main import app

client = TestClient(app)


def make_image_bytes(
    *,
    size: tuple[int, int] = (64, 64),
    color: tuple[int, int, int] = (100, 150, 200),
    fmt: str = "PNG",
) -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", size, color=color).save(buf, format=fmt)
    return buf.getvalue()


def fake_result_stream() -> io.BytesIO:
    return io.BytesIO(make_image_bytes(fmt="JPEG"))


def test_not_image() -> None:
    files = {"file": ("x.txt", b"hello", "text/plain")}
    r = client.post("/api/v1/images/upload", files=files)
    assert r.status_code == 400, r.text
    body = r.json()
    assert body["error"]["code"] in {"UNSUPPORTED_EXTENSION", "NOT_AN_IMAGE"}
    print("not_image:", body["error"])


def test_corrupt_jpeg() -> None:
    files = {"file": ("bad.jpg", b"\xff\xd8\xff\xe0 corrupt", "image/jpeg")}
    r = client.post("/api/v1/images/upload", files=files)
    assert r.status_code == 400, r.text
    print("corrupt:", r.json()["error"])


def test_valid_upload_and_view() -> None:
    data = make_image_bytes()
    files = {"file": ("ok.png", data, "image/png")}
    with patch(
        "app.api.routes.images.auto_remove_watermark",
        return_value=fake_result_stream(),
    ):
        r = client.post("/api/v1/images/upload", files=files)
    assert r.status_code == 200, r.text
    assert r.headers["content-type"].startswith("image/jpeg")
    assert r.content.startswith(b"\xff\xd8")
    print("upload ok: image/jpeg bytes", len(r.content))


if __name__ == "__main__":
    test_not_image()
    test_corrupt_jpeg()
    test_valid_upload_and_view()
    print("All API checks passed.")
