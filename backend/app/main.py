import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import get_settings
from app.core.body_limit import (
    MAX_OCR_BODY_BYTES,
    MAX_PDF_BODY_BYTES,
    BodySizeLimitMiddleware,
)
from app.db.init_db import init_db
from app.routers.auth import router as auth_router
from app.routers.tools import router as tools_router

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(_: FastAPI):
    try:
        init_db()
    except Exception:
        logger.exception("Database initialization failed; starting without account database.")
    yield


def create_app() -> FastAPI:
    settings = get_settings()
    application = FastAPI(
        title=f"{settings.app_name} API",
        description="100+ Online Tools SaaS API",
        version="1.0.0",
        lifespan=lifespan,
    )

    # Registered before CORS so CORS stays outermost and decorates 413 replies.
    application.add_middleware(
        BodySizeLimitMiddleware,
        paths={"/api/tools/pdf-to-word"},
        max_body_bytes=MAX_PDF_BODY_BYTES,
    )
    application.add_middleware(
        BodySizeLimitMiddleware,
        paths={"/api/tools/image-to-text"},
        max_body_bytes=MAX_OCR_BODY_BYTES,
    )
    application.add_middleware(
        CORSMiddleware,
        allow_origins=list(settings.cors_origins),
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
        expose_headers=[
            "Content-Disposition",
            "X-PDF-Pages",
            "X-Conversion-Time-Ms",
        ],
    )

    application.include_router(auth_router)
    application.include_router(tools_router)

    @application.get("/")
    def home():
        return {
            "message": f"Welcome to {settings.app_name} API",
            "status": "running",
        }

    @application.get("/api/health")
    def health():
        return {"status": "healthy"}

    return application


app = create_app()
