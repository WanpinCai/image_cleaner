from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.exceptions import AppError
from app.schemas.errors import ErrorBody, ErrorResponse


def _error_json(
    code: str,
    message: str,
    status_code: int,
) -> JSONResponse:
    body = ErrorResponse(error=ErrorBody(code=code, message=message))
    return JSONResponse(status_code=status_code, content=body.model_dump())


def register_exception_handlers(app: FastAPI) -> None:
    @app.exception_handler(AppError)
    async def app_error_handler(_: Request, exc: AppError) -> JSONResponse:
        return _error_json(exc.code, exc.message, exc.status_code)

    @app.exception_handler(StarletteHTTPException)
    async def http_exception_handler(
        request: Request, exc: StarletteHTTPException,
    ) -> JSONResponse:
        detail = exc.detail
        if isinstance(detail, dict) and "error" in detail:
            err = detail["error"]
            return _error_json(
                err.get("code", "HTTP_ERROR"),
                err.get("message", str(detail)),
                exc.status_code,
            )
        if exc.status_code == 404:
            return _error_json(
                "NOT_FOUND",
                f"接口 {request.url.path} 不存在。"
                "请使用 POST /upload 或 POST /api/v1/images/upload 上传；"
                "Web 界面请打开 http://127.0.0.1:5173",
                404,
            )
        if isinstance(detail, str):
            return _error_json("HTTP_ERROR", detail, exc.status_code)
        return _error_json("HTTP_ERROR", "请求失败", exc.status_code)

    @app.exception_handler(RequestValidationError)
    async def validation_handler(
        _: Request, exc: RequestValidationError,
    ) -> JSONResponse:
        messages: list[str] = []
        for err in exc.errors():
            loc = " → ".join(str(x) for x in err.get("loc", []) if x != "body")
            msg = err.get("msg", "参数无效")
            messages.append(f"{loc}: {msg}" if loc else msg)
        return _error_json(
            "VALIDATION_ERROR",
            "；".join(messages) or "请求参数无效",
            422,
        )

    @app.exception_handler(Exception)
    async def unhandled_handler(_: Request, exc: Exception) -> JSONResponse:
        return _error_json(
            "INTERNAL_ERROR",
            "服务器内部错误，请稍后重试",
            500,
        )
