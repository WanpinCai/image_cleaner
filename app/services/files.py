"""Safe file path resolution and public URL helpers."""

from __future__ import annotations

import re
from pathlib import Path

from fastapi import HTTPException, status

from app.config import settings
from app.exceptions import AppError

_FILENAME_RE = re.compile(r"^[a-zA-Z0-9._-]+$")
_ALLOWED_FOLDERS = {"uploads", "outputs"}


def resolve_storage_path(folder: str, filename: str) -> Path:
    if folder not in _ALLOWED_FOLDERS:
        raise AppError("无效的资源目录", code="INVALID_FOLDER", status_code=400)
    if not _FILENAME_RE.match(filename):
        raise AppError("无效的文件名", code="INVALID_FILENAME", status_code=400)

    base = (
        settings.upload_dir.resolve()
        if folder == "uploads"
        else settings.output_dir.resolve()
    )
    path = (base / filename).resolve()
    if not str(path).startswith(str(base)):
        raise AppError("无效的文件路径", code="INVALID_PATH", status_code=400)
    if not path.is_file():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={
                "error": {
                    "code": "FILE_NOT_FOUND",
                    "message": "文件不存在或已过期",
                }
            },
        )
    return path


def view_url(folder: str, filename: str) -> str:
    return f"/api/v1/images/view/{folder}/{filename}"


def stream_url(folder: str, filename: str) -> str:
    return f"/api/v1/images/stream/{folder}/{filename}"
