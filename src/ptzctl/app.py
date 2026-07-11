"""FastAPI application factory."""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from ptzctl.api.cameras import router as cameras_router
from ptzctl.camera_manager import CameraManager, ConnectFn, default_connect
from ptzctl.config import get_settings, load_cameras
from ptzctl.exceptions import CameraNotFoundError, CameraOfflineError

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("ptzctl")


def _build_lifespan(connect_fn: ConnectFn):
    """Build a lifespan that connects to cameras on startup.

    `connect_fn` is swappable so tests can inject a fake ONVIF connector
    instead of reaching onto the real network.
    """

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        settings = get_settings()
        cameras = load_cameras(settings.cameras_config_path)
        manager = CameraManager(
            cameras, timeout_seconds=settings.onvif_timeout_seconds, connect_fn=connect_fn
        )
        await manager.connect_all()
        app.state.camera_manager = manager
        logger.info("ptzctl started with %d camera(s) configured", len(cameras))
        yield

    return lifespan


def create_app(connect_fn: ConnectFn = default_connect) -> FastAPI:
    app = FastAPI(title="ptzctl", version="0.1.0", lifespan=_build_lifespan(connect_fn))

    @app.exception_handler(CameraNotFoundError)
    async def _camera_not_found(request: Request, exc: CameraNotFoundError) -> JSONResponse:
        return JSONResponse(status_code=404, content={"detail": str(exc)})

    @app.exception_handler(CameraOfflineError)
    async def _camera_offline(request: Request, exc: CameraOfflineError) -> JSONResponse:
        return JSONResponse(status_code=503, content={"detail": str(exc)})

    @app.get("/health")
    async def health() -> dict[str, str]:
        return {"status": "ok"}

    app.include_router(cameras_router)

    return app


app = create_app()
