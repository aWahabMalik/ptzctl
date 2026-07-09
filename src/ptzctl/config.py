"""Application settings and camera configuration loading."""

from __future__ import annotations

from pathlib import Path

import yaml
from pydantic import BaseModel, Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class CameraConfig(BaseModel):
    """Static configuration for a single ONVIF camera, as read from YAML."""

    id: str
    name: str
    host: str
    port: int = 80
    username: str
    password: str


class Settings(BaseSettings):
    """Runtime settings, loaded from environment variables / .env."""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    cameras_config_path: Path = Field(default=Path("cameras.yaml"))
    onvif_timeout_seconds: float = Field(default=5.0)
    host: str = Field(default="0.0.0.0")
    port: int = Field(default=8000)


def load_cameras(path: Path) -> list[CameraConfig]:
    """Load and validate the camera list from a YAML file.

    Raises FileNotFoundError if the path does not exist, so misconfiguration
    is caught loudly at startup rather than silently producing zero cameras.
    """
    if not path.exists():
        raise FileNotFoundError(
            f"Camera config file not found: {path}. "
            "Copy cameras.example.yaml to cameras.yaml (or set "
            "CAMERAS_CONFIG_PATH) and fill in your camera details."
        )

    raw = yaml.safe_load(path.read_text()) or {}
    entries = raw.get("cameras", [])
    return [CameraConfig(**entry) for entry in entries]


def get_settings() -> Settings:
    return Settings()
