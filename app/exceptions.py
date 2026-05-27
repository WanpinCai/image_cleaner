"""Application errors with stable codes for the frontend."""

from __future__ import annotations


class AppError(Exception):
    """Base error mapped to a JSON error response."""

    def __init__(
        self,
        message: str,
        *,
        code: str = "INTERNAL_ERROR",
        status_code: int = 500,
    ) -> None:
        self.message = message
        self.code = code
        self.status_code = status_code
        super().__init__(message)


class ImageValidationError(AppError):
    """Uploaded bytes are not a valid/decodable image."""

    def __init__(self, message: str, *, code: str = "INVALID_IMAGE") -> None:
        super().__init__(message, code=code, status_code=400)


class ProcessingError(AppError):
    """Watermark removal or inpaint failed."""

    def __init__(self, message: str, *, code: str = "PROCESSING_FAILED") -> None:
        super().__init__(message, code=code, status_code=422)
