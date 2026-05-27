from pydantic import BaseModel, Field


class ErrorBody(BaseModel):
    code: str = Field(..., examples=["INVALID_IMAGE"])
    message: str = Field(..., examples=["上传的文件不是有效的图片"])


class ErrorResponse(BaseModel):
    error: ErrorBody
