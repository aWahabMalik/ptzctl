"""Standalone ONVIF PTZ diagnostic: dumps node/config info and tries a raw move.

Run with the project venv:
    .venv/Scripts/python scripts/diagnose_ptz.py
"""

from __future__ import annotations

import asyncio
import sys
from pathlib import Path

import yaml
from onvif import ONVIFCamera

CAMERAS_YAML = Path(__file__).resolve().parent.parent / "cameras.yaml"


async def main() -> None:
    raw = yaml.safe_load(CAMERAS_YAML.read_text())
    cam_cfg = raw["cameras"][0]

    camera = ONVIFCamera(cam_cfg["host"], cam_cfg["port"], cam_cfg["username"], cam_cfg["password"])
    await camera.update_xaddrs()

    media = await camera.create_media_service()
    ptz = await camera.create_ptz_service()

    devicemgmt = await camera.create_devicemgmt_service()
    info = await devicemgmt.GetDeviceInformation()
    print(f"Device info: {info}")

    profiles = await media.GetProfiles()
    profile = profiles[0]
    print(f"Profile token: {profile.token}")
    ptz_cfg = getattr(profile, "PTZConfiguration", None)
    print(f"Profile.PTZConfiguration: {ptz_cfg}")

    nodes = await ptz.GetNodes()
    for node in nodes:
        print("\n--- PTZ Node ---")
        print(f"token: {node.token}")
        print(f"SupportedPTZSpaces: {node.SupportedPTZSpaces}")
        print(f"MaximumNumberOfPresets: {getattr(node, 'MaximumNumberOfPresets', None)}")

    if ptz_cfg is not None:
        try:
            options = await ptz.GetConfigurationOptions({"ConfigurationToken": ptz_cfg.token})
            print("\n--- ConfigurationOptions ---")
            print(options)
        except Exception as e:
            print(f"GetConfigurationOptions failed: {e!r}")

    print("\n--- GetStatus before move ---")
    status_before = await ptz.GetStatus({"ProfileToken": profile.token})
    print(status_before)

    print("\n--- Sending ContinuousMove (pan=-1, tilt=-1) with generic space ---")
    await ptz.ContinuousMove(
        {
            "ProfileToken": profile.token,
            "Velocity": {
                "PanTilt": {
                    "x": -1.0,
                    "y": -1.0,
                    "space": "http://www.onvif.org/ver10/tptz/PanTiltSpaces/VelocityGenericSpace",
                },
            },
        }
    )
    await asyncio.sleep(2)
    print("\n--- GetStatus during move (before Stop) ---")
    status_during = await ptz.GetStatus({"ProfileToken": profile.token})
    print(status_during)

    await ptz.Stop({"ProfileToken": profile.token, "PanTilt": True, "Zoom": True})

    print("\n--- Sending ContinuousMove WITHOUT space attribute ---")
    await ptz.ContinuousMove(
        {
            "ProfileToken": profile.token,
            "Velocity": {
                "PanTilt": {"x": -1.0, "y": -1.0},
            },
        }
    )
    await asyncio.sleep(2)
    print("\n--- GetStatus during move (no-space variant) ---")
    status_during2 = await ptz.GetStatus({"ProfileToken": profile.token})
    print(status_during2)
    await ptz.Stop({"ProfileToken": profile.token, "PanTilt": True, "Zoom": True})

    import datetime

    print("\n--- Sending ContinuousMove WITH explicit Timeout ---")
    await ptz.ContinuousMove(
        {
            "ProfileToken": profile.token,
            "Velocity": {
                "PanTilt": {
                    "x": -1.0,
                    "y": -1.0,
                    "space": "http://www.onvif.org/ver10/tptz/PanTiltSpaces/VelocityGenericSpace",
                },
            },
            "Timeout": datetime.timedelta(seconds=5),
        }
    )
    await asyncio.sleep(2)
    print("\n--- GetStatus during move (with Timeout) ---")
    status_during3 = await ptz.GetStatus({"ProfileToken": profile.token})
    print(status_during3)
    await ptz.Stop({"ProfileToken": profile.token, "PanTilt": True, "Zoom": True})

    print("\n--- Trying RelativeMove ---")
    try:
        await ptz.RelativeMove(
            {
                "ProfileToken": profile.token,
                "Translation": {
                    "PanTilt": {
                        "x": 0.3,
                        "y": 0.0,
                        "space": "http://www.onvif.org/ver10/tptz/PanTiltSpaces/TranslationGenericSpace",
                    },
                },
            }
        )
        print("RelativeMove: no exception raised")
    except Exception as e:
        print(f"RelativeMove failed: {e!r}")
    await asyncio.sleep(2)

    print("\n--- Trying GotoHomePosition ---")
    try:
        await ptz.GotoHomePosition({"ProfileToken": profile.token})
        print("GotoHomePosition: no exception raised")
    except Exception as e:
        print(f"GotoHomePosition failed: {e!r}")
    await asyncio.sleep(2)

    print("\n--- Trying ContinuousMove with FOV velocity space (larger values) ---")
    try:
        await ptz.ContinuousMove(
            {
                "ProfileToken": profile.token,
                "Velocity": {
                    "PanTilt": {
                        "x": -5.0,
                        "y": -5.0,
                        "space": "http://www.onvif.org/ver10/tptz/PanTiltSpaces/VelocitySpaceFOV",
                    },
                },
            }
        )
        print("ContinuousMove (FOV space): no exception raised")
    except Exception as e:
        print(f"ContinuousMove (FOV space) failed: {e!r}")
    await asyncio.sleep(2)
    await ptz.Stop({"ProfileToken": profile.token, "PanTilt": True, "Zoom": True})


if __name__ == "__main__":
    asyncio.run(main())
