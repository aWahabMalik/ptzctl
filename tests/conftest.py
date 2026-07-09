"""Shared test fixtures: a fake ONVIF layer so no real camera is needed."""

from __future__ import annotations

from dataclasses import dataclass, field
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from ptzctl.app import create_app
from ptzctl.camera_manager import OnvifClient
from ptzctl.config import CameraConfig


@dataclass
class FakePTZService:
    profile_token: str
    position: SimpleNamespace = field(
        default_factory=lambda: SimpleNamespace(
            PanTilt=SimpleNamespace(x=0.0, y=0.0), Zoom=SimpleNamespace(x=0.0)
        )
    )
    presets: dict[str, str] = field(default_factory=dict)
    calls: list[tuple[str, dict]] = field(default_factory=list)
    _next_preset_id: int = 0

    async def GetStatus(self, params):
        self.calls.append(("GetStatus", params))
        return SimpleNamespace(Position=self.position)

    async def ContinuousMove(self, params):
        self.calls.append(("ContinuousMove", params))

    async def Stop(self, params):
        self.calls.append(("Stop", params))

    async def GotoHomePosition(self, params):
        self.calls.append(("GotoHomePosition", params))

    async def GetPresets(self, params):
        self.calls.append(("GetPresets", params))
        return [
            SimpleNamespace(token=token, Name=name) for token, name in self.presets.items()
        ]

    async def SetPreset(self, params):
        self.calls.append(("SetPreset", params))
        self._next_preset_id += 1
        token = f"preset{self._next_preset_id}"
        self.presets[token] = params["PresetName"]
        return token

    async def GotoPreset(self, params):
        self.calls.append(("GotoPreset", params))


UNREACHABLE_HOST = "unreachable.invalid"


async def fake_connect(config: CameraConfig) -> OnvifClient:
    if config.host == UNREACHABLE_HOST:
        raise ConnectionError("simulated unreachable camera")
    ptz_service = FakePTZService(profile_token=f"profile-{config.id}")
    return OnvifClient(
        camera=None,
        media_service=None,
        ptz_service=ptz_service,
        profile_token=ptz_service.profile_token,
    )


TEST_CAMERAS = [
    CameraConfig(
        id="cam1",
        name="Camera One",
        host="192.168.1.50",
        port=80,
        username="user",
        password="pass",
    ),
    CameraConfig(
        id="cam2",
        name="Camera Two (offline)",
        host=UNREACHABLE_HOST,
        port=80,
        username="user",
        password="pass",
    ),
]


@pytest.fixture
def cameras_yaml(tmp_path, monkeypatch):
    content = "cameras:\n"
    for cam in TEST_CAMERAS:
        content += (
            f"  - id: {cam.id}\n"
            f"    name: {cam.name}\n"
            f"    host: {cam.host}\n"
            f"    port: {cam.port}\n"
            f"    username: {cam.username}\n"
            f"    password: {cam.password}\n"
        )
    path = tmp_path / "cameras.yaml"
    path.write_text(content)
    monkeypatch.setenv("CAMERAS_CONFIG_PATH", str(path))
    return path


@pytest.fixture
def client(cameras_yaml):
    app = create_app(connect_fn=fake_connect)
    with TestClient(app) as test_client:
        yield test_client
