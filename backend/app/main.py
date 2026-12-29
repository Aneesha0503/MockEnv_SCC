"""FastAPI application entrypoint for the SCC Mock Manufacturing Enterprise Environment."""

from __future__ import annotations

import logging

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.admin import router as admin_router
from app.api.source import router as source_router
from app.db import create_db_engine, create_session_factory
from app.errors import ApiError
from app.settings import Settings, load_settings

logger = logging.getLogger("scc_mock")


def create_app(settings: Settings | None = None) -> FastAPI:
    cfg = settings or load_settings()
    cfg.storage_root.mkdir(parents=True, exist_ok=True)

    app = FastAPI(
        title="KAW Mock Enterprise Environment API",
        version=cfg.app_version,
        description="Synthetic manufacturing enterprise mock source-system and control APIs (Stage 01).",
    )
    app.state.settings = cfg
    app.state.engine = create_db_engine(cfg.mock_db_url)
    app.state.session_factory = create_session_factory(app.state.engine)

    app.add_middleware(
        CORSMiddleware,
        allow_origins=list(cfg.frontend_origins),
        allow_credentials=False,
        allow_methods=["GET", "POST", "OPTIONS"],
        allow_headers=["Authorization", "Content-Type"],
        expose_headers=["Content-Disposition", "X-Content-SHA256"],
    )

    @app.exception_handler(ApiError)
    async def handle_api_error(_request: Request, exc: ApiError) -> JSONResponse:
        return JSONResponse(status_code=exc.status_code, content=exc.to_payload())

    @app.exception_handler(RequestValidationError)
    async def handle_validation_error(_request: Request, exc: RequestValidationError) -> JSONResponse:
        details = [
            {
                "path": ".".join(str(loc) for loc in err.get("loc", []) if loc != "body"),
                "message": err.get("msg", "Invalid value"),
            }
            for err in exc.errors()
        ]
        return JSONResponse(
            status_code=422,
            content={
                "error": {
                    "code": "VALIDATION_ERROR",
                    "message": "Invalid request payload or query parameters",
                    "details": details,
                }
            },
        )

    @app.exception_handler(HTTPException)
    async def handle_http_exception(_request: Request, exc: HTTPException) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content={
                "error": {
                    "code": f"HTTP_{exc.status_code}",
                    "message": str(exc.detail),
                    "details": [],
                }
            },
        )

    @app.exception_handler(Exception)
    async def handle_unexpected_error(_request: Request, exc: Exception) -> JSONResponse:
        logger.exception("Unhandled server error: %s", type(exc).__name__)
        return JSONResponse(
            status_code=500,
            content={
                "error": {
                    "code": "INTERNAL_ERROR",
                    "message": "An unexpected internal error occurred",
                    "details": [],
                }
            },
        )

    @app.get("/healthz", tags=["health"])
    def healthz() -> dict[str, str]:
        return {"status": "ok", "version": cfg.app_version}

    from app.api.doc_library_admin import router as doc_library_admin_router
    from app.api.doc_maker_admin import router as doc_maker_admin_router
    from app.api.lifecycles_admin import router as lifecycles_admin_router
    from app.api.synth_admin import router as synth_admin_router
    from app.api.v4_admin import router as v4_admin_router
    from app.api.v4_source import router as v4_source_router

    app.include_router(admin_router)
    app.include_router(doc_maker_admin_router)
    app.include_router(doc_library_admin_router)
    app.include_router(lifecycles_admin_router)
    app.include_router(synth_admin_router)
    app.include_router(v4_admin_router)
    app.include_router(v4_source_router)
    app.include_router(source_router)
    return app

