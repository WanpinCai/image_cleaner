from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from app.api.routes import images_router
from app.api.routes.images import upload_image
from app.config import settings
from app.handlers import register_exception_handlers
from app.schemas.image import ImageUploadResponse


@asynccontextmanager
async def lifespan(_: FastAPI):
    settings.upload_dir.mkdir(parents=True, exist_ok=True)
    settings.output_dir.mkdir(parents=True, exist_ok=True)
    yield


app = FastAPI(
    title=settings.app_name,
    debug=settings.debug,
    lifespan=lifespan,
)

register_exception_handlers(app)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(images_router, prefix="/api/v1")

# Short aliases expected by clients/docs
app.add_api_route(
    "/upload",
    upload_image,
    methods=["POST"],
    tags=["images"],
    response_model=ImageUploadResponse,
)
app.add_api_route(
    "/api/v1/upload",
    upload_image,
    methods=["POST"],
    tags=["images"],
    response_model=ImageUploadResponse,
)


@app.get("/")
async def root() -> dict:
    return {
        "name": settings.app_name,
        "docs": "/docs",
        "health": "/health",
        "upload": "POST /upload 或 POST /api/v1/images/upload",
        "frontend": "http://127.0.0.1:5173",
    }


settings.upload_dir.mkdir(parents=True, exist_ok=True)
settings.output_dir.mkdir(parents=True, exist_ok=True)

app.mount(
    "/files/uploads",
    StaticFiles(directory=str(settings.upload_dir)),
    name="uploads",
)
app.mount(
    "/files/outputs",
    StaticFiles(directory=str(settings.output_dir)),
    name="outputs",
)


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}
