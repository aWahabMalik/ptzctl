"""CameraManager: owns one cached ONVIF client per configured camera."""

from __future__ import annotations

import asyncio
import logging
from dataclasses import dataclass
from typing import Any, Awaitable, Callable

from .config import CameraConfig
from .exceptions import CameraNotFoundError, CameraOfflineError
from .schemas import PTZPosition

logger = logging.getLogger("ptzctl.camera_manager")


@dataclass
class OnvifClient:
    """Live ONVIF service handles for a single camera."""

    camera: Any
    media_service: Any
    ptz_service: Any
    profile_token: str


@dataclass
class CameraEntry:
    config: CameraConfig
    online: bool = False
    client: OnvifClient | None = None


async def default_connect(config: CameraConfig) -> OnvifClient:
    """Connect to a camera over ONVIF and cache its media profile token.

    Imports onvif lazily so the rest of the package (and tests) can run
    without the onvif-zeep-async dependency's transitive requirements
    (e.g. a WSDL cache directory) being set up.
    """
    from onvif import ONVIFCamera

    camera = ONVIFCamera(config.host, config.port, config.username, config.password)
    await camera.update_xaddrs()

    media_service = await camera.create_media_service()
    profiles = await media_service.GetProfiles()
    if not profiles:
        raise RuntimeError(f"Camera {config.id} returned no media profiles")
    profile_token = profiles[0].token

    ptz_service = await camera.create_ptz_service()

    return OnvifClient(
        camera=camera,
        media_service=media_service,
        ptz_service=ptz_service,
        profile_token=profile_token,
    )


ConnectFn = Callable[[CameraConfig], Awaitable[OnvifClient]]


class CameraManager:
    """Owns one cached ONVIF client per configured camera.

    Connections are established once (`connect_all`, normally called from
    the FastAPI lifespan). A camera that fails to connect is marked offline
    rather than raising, so one dead camera can never block startup or take
    down the whole API. Every ONVIF call is wrapped in a timeout and demotes
    the camera to offline on failure.
    """

    def __init__(
        self,
        cameras: list[CameraConfig],
        timeout_seconds: float = 5.0,
        connect_fn: ConnectFn = default_connect,
    ) -> None:
        self._entries: dict[str, CameraEntry] = {
            cfg.id: CameraEntry(config=cfg) for cfg in cameras
        }
        self._timeout = timeout_seconds
        self._connect_fn = connect_fn

    async def connect_all(self) -> None:
        await asyncio.gather(*(self._connect_one(cid) for cid in self._entries))

    async def _connect_one(self, camera_id: str) -> None:
        entry = self._entries[camera_id]
        try:
            client = await asyncio.wait_for(
                self._connect_fn(entry.config), timeout=self._timeout
            )
            entry.client = client
            entry.online = True
            logger.info("camera connected", extra={"camera_id": camera_id})
        except Exception:
            entry.client = None
            entry.online = False
            logger.warning(
                "camera unreachable, marking offline",
                extra={"camera_id": camera_id},
                exc_info=True,
            )

    async def reconnect(self, camera_id: str) -> bool:
        """Retry connecting to a single (presumably offline) camera."""
        self.get_entry(camera_id)  # raises CameraNotFoundError if unknown
        await self._connect_one(camera_id)
        return self._entries[camera_id].online

    def list_cameras(self) -> list[CameraEntry]:
        return list(self._entries.values())

    def get_entry(self, camera_id: str) -> CameraEntry:
        entry = self._entries.get(camera_id)
        if entry is None:
            raise CameraNotFoundError(camera_id)
        return entry

    def _get_online_client(self, camera_id: str) -> OnvifClient:
        entry = self.get_entry(camera_id)
        if not entry.online or entry.client is None:
            raise CameraOfflineError(camera_id)
        return entry.client

    async def _call(self, camera_id: str, coro_factory: Callable[[OnvifClient], Awaitable[Any]]) -> Any:
        """Run an ONVIF call with a timeout, marking the camera offline on failure."""
        client = self._get_online_client(camera_id)
        try:
            return await asyncio.wait_for(coro_factory(client), timeout=self._timeout)
        except CameraOfflineError:
            raise
        except Exception:
            self._entries[camera_id].online = False
            logger.warning(
                "onvif call failed, marking camera offline",
                extra={"camera_id": camera_id},
                exc_info=True,
            )
            raise CameraOfflineError(camera_id) from None

    async def get_status(self, camera_id: str) -> PTZPosition | None:
        status = await self._call(
            camera_id,
            lambda c: c.ptz_service.GetStatus({"ProfileToken": c.profile_token}),
        )
        position = getattr(status, "Position", None)
        if position is None:
            return None
        pan_tilt = getattr(position, "PanTilt", None)
        zoom = getattr(position, "Zoom", None)
        return PTZPosition(
            pan=getattr(pan_tilt, "x", 0.0) if pan_tilt is not None else 0.0,
            tilt=getattr(pan_tilt, "y", 0.0) if pan_tilt is not None else 0.0,
            zoom=getattr(zoom, "x", 0.0) if zoom is not None else 0.0,
        )

    async def continuous_move(self, camera_id: str, pan: float, tilt: float, zoom: float) -> None:
        await self._call(
            camera_id,
            lambda c: c.ptz_service.ContinuousMove(
                {
                    "ProfileToken": c.profile_token,
                    "Velocity": {
                        "PanTilt": {
                            "x": pan,
                            "y": tilt,
                            "space": "http://www.onvif.org/ver10/tptz/PanTiltSpaces/VelocityGenericSpace",
                        },
                        "Zoom": {
                            "x": zoom,
                            "space": "http://www.onvif.org/ver10/tptz/ZoomSpaces/VelocityGenericSpace",
                        },
                    },
                }
            ),
        )

    async def stop(self, camera_id: str) -> None:
        await self._call(
            camera_id,
            lambda c: c.ptz_service.Stop(
                {"ProfileToken": c.profile_token, "PanTilt": True, "Zoom": True}
            ),
        )

    async def goto_home(self, camera_id: str) -> None:
        await self._call(
            camera_id,
            lambda c: c.ptz_service.GotoHomePosition({"ProfileToken": c.profile_token}),
        )

    async def list_presets(self, camera_id: str) -> list[tuple[str, str]]:
        presets = await self._call(
            camera_id,
            lambda c: c.ptz_service.GetPresets({"ProfileToken": c.profile_token}),
        )
        return [(p.token, p.Name) for p in presets]

    async def save_preset(self, camera_id: str, name: str) -> tuple[str, str]:
        result = await self._call(
            camera_id,
            lambda c: c.ptz_service.SetPreset(
                {"ProfileToken": c.profile_token, "PresetName": name}
            ),
        )
        token = result if isinstance(result, str) else getattr(result, "PresetToken", result)
        return token, name

    async def goto_preset(self, camera_id: str, preset_token: str) -> None:
        await self._call(
            camera_id,
            lambda c: c.ptz_service.GotoPreset(
                {"ProfileToken": c.profile_token, "PresetToken": preset_token}
            ),
        )
