"""Camera and PTZ control endpoints."""

from __future__ import annotations

import logging
from typing import Annotated

from fastapi import APIRouter, Depends

from ..camera_manager import CameraManager
from ..dependencies import get_camera_manager
from ..schemas import (
    CameraStatus,
    CameraSummary,
    MoveRequest,
    OkResponse,
    PresetCreateRequest,
    PresetCreateResponse,
    PresetSummary,
)

router = APIRouter(prefix="/cameras", tags=["cameras"])
ptz_logger = logging.getLogger("ptzctl.ptz")

Manager = Annotated[CameraManager, Depends(get_camera_manager)]


@router.get("", response_model=list[CameraSummary])
async def list_cameras(manager: Manager) -> list[CameraSummary]:
    return [
        CameraSummary(id=entry.config.id, name=entry.config.name, online=entry.online)
        for entry in manager.list_cameras()
    ]


@router.get("/{camera_id}/status", response_model=CameraStatus)
async def get_camera_status(camera_id: str, manager: Manager) -> CameraStatus:
    entry = manager.get_entry(camera_id)
    position = None
    if entry.online:
        position = await manager.get_status(camera_id)
    return CameraStatus(
        id=entry.config.id,
        name=entry.config.name,
        online=entry.online,
        position=position,
    )


@router.post("/{camera_id}/move", response_model=OkResponse)
async def move_camera(camera_id: str, body: MoveRequest, manager: Manager) -> OkResponse:
    ptz_logger.info(
        "ptz move",
        extra={
            "camera_id": camera_id,
            "pan": body.pan,
            "tilt": body.tilt,
            "zoom": body.zoom,
        },
    )
    await manager.continuous_move(camera_id, body.pan, body.tilt, body.zoom)
    return OkResponse()


@router.post("/{camera_id}/stop", response_model=OkResponse)
async def stop_camera(camera_id: str, manager: Manager) -> OkResponse:
    ptz_logger.info("ptz stop", extra={"camera_id": camera_id})
    await manager.stop(camera_id)
    return OkResponse()


@router.post("/{camera_id}/goto-home", response_model=OkResponse)
async def goto_home(camera_id: str, manager: Manager) -> OkResponse:
    ptz_logger.info("ptz goto-home", extra={"camera_id": camera_id})
    await manager.goto_home(camera_id)
    return OkResponse()


@router.get("/{camera_id}/presets", response_model=list[PresetSummary])
async def list_presets(camera_id: str, manager: Manager) -> list[PresetSummary]:
    presets = await manager.list_presets(camera_id)
    return [PresetSummary(token=token, name=name) for token, name in presets]


@router.post("/{camera_id}/presets", response_model=PresetCreateResponse)
async def create_preset(
    camera_id: str, body: PresetCreateRequest, manager: Manager
) -> PresetCreateResponse:
    ptz_logger.info(
        "ptz save-preset", extra={"camera_id": camera_id, "preset_name": body.name}
    )
    token, name = await manager.save_preset(camera_id, body.name)
    return PresetCreateResponse(token=token, name=name)


@router.post("/{camera_id}/presets/{preset_token}/goto", response_model=OkResponse)
async def goto_preset(camera_id: str, preset_token: str, manager: Manager) -> OkResponse:
    ptz_logger.info(
        "ptz goto-preset", extra={"camera_id": camera_id, "preset_token": preset_token}
    )
    await manager.goto_preset(camera_id, preset_token)
    return OkResponse()
