"""FastAPI dependency providers.

Phase 1 is LAN-only with no auth. Routes depend on `get_camera_manager` for
data access; a phase-2 auth dependency (e.g. `require_api_key`) can be added
here and layered onto the router without touching CameraManager itself.
"""

from __future__ import annotations

from fastapi import Request

from .camera_manager import CameraManager


def get_camera_manager(request: Request) -> CameraManager:
    return request.app.state.camera_manager
