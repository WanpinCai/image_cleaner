#!/usr/bin/env python3
"""Quick checks for upload validation and error JSON shape."""

import io
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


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
    from PIL import Image

    buf = io.BytesIO()
    Image.new("RGB", (64, 64), color=(100, 150, 200)).save(buf, format="PNG")
    data = buf.getvalue()

    files = {"file": ("ok.png", data, "image/png")}
    r = client.post("/api/v1/images/upload", files=files)
    assert r.status_code == 200, r.text
    body = r.json()
    view = body["original"]["view"]
    vr = client.get(view)
    assert vr.status_code == 200
    assert vr.headers["content-type"].startswith("image/")
    print("view ok:", view, "bytes", len(vr.content))


if __name__ == "__main__":
    test_not_image()
    test_corrupt_jpeg()
    test_valid_upload_and_view()
    print("All API checks passed.")
