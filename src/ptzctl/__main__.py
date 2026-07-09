"""Entrypoint for `python -m ptzctl`."""

from __future__ import annotations

import uvicorn

from .config import get_settings


def main() -> None:
    settings = get_settings()
    uvicorn.run("ptzctl.app:app", host=settings.host, port=settings.port)


if __name__ == "__main__":
    main()
