"""FastAPI application entrypoint with CORS, rate limiting, security headers, and error handling."""

import logging
import os
import sys
import time
from collections import defaultdict, deque
from contextlib import asynccontextmanager
from pathlib import Path

_APP_FILE = Path(__file__).resolve()
_BACKEND_DIR = str(_APP_FILE.parents[1] if len(_APP_FILE.parents) > 1 else _APP_FILE.parent)
if _BACKEND_DIR not in sys.path:
    sys.path.insert(0, _BACKEND_DIR)

from fastapi import FastAPI, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.routes import (
    analytics,
    auth,
    characters,
    health,
    media,
    operations,
    projects,
    publishing,
    render,
    scenes,
    stories,
    translation,
    video,
    voice,
    workers,
)
from app.core.config import get_settings
from app.core.logging import configure_logging

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = get_settings()
    configure_logging(debug=settings.app_debug)
    logger.info("Starting %s in %s mode", settings.app_name, settings.app_env)
    yield
    logger.info("Shutting down %s", settings.app_name)


def create_app() -> FastAPI:
    settings = get_settings()

    app = FastAPI(
        title=settings.app_name,
        version="1.0.0",
        description="AI-Powered Multilingual Mythology Video Production SaaS Backend",
        lifespan=lifespan,
    )

    allowed_origins = list(dict.fromkeys([
        *settings.cors_origin_list,
        *(
            [settings.frontend_origin.strip().rstrip("/")]
            if settings.frontend_origin.strip()
            else []
        ),
    ]))
    vercel_cors_regex = (
        r"^https://.*\.vercel\.app$"
        if os.environ.get("VERCEL") and settings.app_env != "production"
        else None
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=allowed_origins,
        allow_origin_regex=settings.cors_origin_regex or vercel_cors_regex,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["Authorization", "Content-Type"],
    )

    # Lightweight sliding-window IP rate limiter for API protection (disabled in unit tests via env)
    request_windows: dict[str, deque[float]] = defaultdict(deque)

    @app.middleware("http")
    async def security_and_rate_limit_middleware(request: Request, call_next):
        if settings.app_env != "test" and request.url.path.startswith("/api/"):
            client_ip = request.client.host if request.client else "unknown"
            now = time.monotonic()
            window = request_windows[client_ip]
            while window and now - window[0] > 60.0:
                window.popleft()
            if len(window) >= settings.rate_limit_per_minute:
                return JSONResponse(
                    status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                    content={"detail": "Rate limit exceeded. Please retry shortly."},
                )
            window.append(now)

        response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        return response

    @app.exception_handler(Exception)
    async def unhandled_exception_handler(request: Request, exc: Exception):
        logger.exception("Unhandled error on %s %s", request.method, request.url.path)
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content={"detail": "An internal server error occurred."},
        )

    app.include_router(health.router)
    app.include_router(auth.router)
    app.include_router(projects.router)
    app.include_router(stories.router)
    app.include_router(scenes.router)
    app.include_router(characters.router)
    app.include_router(translation.router)
    app.include_router(voice.router)
    app.include_router(render.router)
    app.include_router(video.router)
    app.include_router(workers.router)
    app.include_router(media.router)
    app.include_router(publishing.router)
    app.include_router(analytics.router)
    app.include_router(operations.router)

    @app.get("/", tags=["Health"])
    def root_status() -> dict[str, object]:
        return {
            "service": settings.app_name,
            "environment": settings.app_env,
            "status": "ok",
            "health": "/health",
            "docs": "/docs",
        }

    return app


app = create_app()
