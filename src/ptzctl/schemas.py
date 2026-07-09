"""Pydantic request/response models for the API."""

from __future__ import annotations

from pydantic import BaseModel, Field


class CameraSummary(BaseModel):
    id: str
    name: str
    online: bool


class PTZPosition(BaseModel):
    pan: float
    tilt: float
    zoom: float


class CameraStatus(BaseModel):
    id: str
    name: str
    online: bool
    position: PTZPosition | None = None


class MoveRequest(BaseModel):
    pan: float = Field(ge=-1.0, le=1.0, description="Pan velocity, -1.0..1.0")
    tilt: float = Field(ge=-1.0, le=1.0, description="Tilt velocity, -1.0..1.0")
    zoom: float = Field(ge=-1.0, le=1.0, description="Zoom velocity, -1.0..1.0")


class PresetSummary(BaseModel):
    token: str
    name: str


class PresetCreateRequest(BaseModel):
    name: str = Field(min_length=1, max_length=64)


class PresetCreateResponse(BaseModel):
    token: str
    name: str


class ErrorResponse(BaseModel):
    detail: str


class OkResponse(BaseModel):
    ok: bool = True
