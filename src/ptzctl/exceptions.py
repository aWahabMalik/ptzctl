"""Domain exceptions raised by CameraManager and translated to HTTP responses."""

from __future__ import annotations


class CameraNotFoundError(Exception):
    def __init__(self, camera_id: str) -> None:
        self.camera_id = camera_id
        super().__init__(f"Unknown camera id: {camera_id}")


class CameraOfflineError(Exception):
    def __init__(self, camera_id: str) -> None:
        self.camera_id = camera_id
        super().__init__(f"Camera is offline: {camera_id}")
