# ptzctl

A FastAPI backend for controlling PTZ (pan-tilt-zoom) cameras on a local
network over ONVIF. Phase 1: LAN-only, no authentication on the API itself.

## Features

- Connects to all configured cameras once at startup and caches the ONVIF
  client + media profile token per camera (no reconnect per request)
- Cameras that are unreachable at startup (or that fail mid-session) are
  marked offline instead of crashing the API or blocking other cameras
- Every ONVIF call is wrapped in a timeout (default 5s)
- Continuous-move PTZ control, stop, goto-home, and preset management
- Structured logging of every PTZ command, tagged with the camera id

## Requirements

- Python 3.11+
- Cameras that support ONVIF PTZ (profile S) with an ONVIF user account

## Setup

```bash
python -m venv .venv
source .venv/bin/activate  # or .venv\Scripts\activate on Windows
pip install -e ".[dev]"

cp cameras.example.yaml cameras.yaml
cp .env.example .env
# edit cameras.yaml with your camera hosts/credentials
```

Run the server:

```bash
python -m ptzctl
# or: uvicorn ptzctl.app:app --host 0.0.0.0 --port 8000 --reload
```

Run the tests (no real camera needed — the ONVIF layer is mocked):

```bash
pytest
```

## Configuration

### `cameras.yaml`

```yaml
cameras:
  - id: lobby
    name: Lobby PTZ Camera
    host: 192.168.1.50
    port: 80
    username: onvif_user
    password: change_me
```

### `.env`

| Variable                | Default          | Description                                  |
|--------------------------|------------------|-----------------------------------------------|
| `CAMERAS_CONFIG_PATH`    | `cameras.yaml`   | Path to the camera YAML file                  |
| `ONVIF_TIMEOUT_SECONDS`  | `5`              | Timeout applied to every ONVIF call           |
| `HOST`                   | `0.0.0.0`        | Bind host for `python -m ptzctl`               |
| `PORT`                   | `8000`           | Bind port for `python -m ptzctl`               |

## Enabling ONVIF on common cameras

**Hikvision**: Configuration → Network → Advanced Settings → Integration
Protocol → enable "ONVIF", then add an ONVIF user under the "ONVIF" tab (this
is often a *separate* user list from the main device login) with at least
"Media" and "PTZ" permissions.

**Dahua**: Setup → Network → Port, confirm the ONVIF port (default 80), then
Setup → System → Account → add a user and make sure "ONVIF" is enabled for
that account under its permission group. Some Dahua firmwares also have a
dedicated Setup → Network → ONVIF toggle that must be turned on.

For both vendors: use a dedicated ONVIF-only account rather than the admin
login where possible, and confirm the camera's date/time is correct — ONVIF's
WS-Security handshake can fail silently if the clock has drifted.

## API

All responses are JSON. Unknown camera ids return `404`; a camera that is
configured but currently unreachable returns `503` for any endpoint that
needs to talk to it.

### `GET /health`

```bash
curl http://localhost:8000/health
```

### `GET /cameras`

List all configured cameras with online/offline status.

```bash
curl http://localhost:8000/cameras
```

### `GET /cameras/{id}/status`

Online status plus current PTZ position (if the camera is online and
reports one).

```bash
curl http://localhost:8000/cameras/lobby/status
```

### `POST /cameras/{id}/move`

Continuous move. `pan`, `tilt`, `zoom` are velocities in `-1.0..1.0`.

```bash
curl -X POST http://localhost:8000/cameras/lobby/move \
  -H "Content-Type: application/json" \
  -d '{"pan": 0.5, "tilt": 0.0, "zoom": 0.0}'
```

Some budget PT/PTZ cameras (e.g. Hikvision ODS-2DE2C400MWG-E) can only drive
one axis at a time at the hardware level: a request with both `pan` and
`tilt` non-zero is accepted by the camera without error but only one (or
neither) axis actually moves. If diagonal movement silently does nothing on
your camera, send pan and tilt as separate sequential requests instead.

### `POST /cameras/{id}/stop`

Stop all movement.

```bash
curl -X POST http://localhost:8000/cameras/lobby/stop
```

### `POST /cameras/{id}/goto-home`

Go to the camera's home position.

```bash
curl -X POST http://localhost:8000/cameras/lobby/goto-home
```

### `GET /cameras/{id}/presets`

List saved presets.

```bash
curl http://localhost:8000/cameras/lobby/presets
```

### `POST /cameras/{id}/presets`

Save the current position as a new preset.

```bash
curl -X POST http://localhost:8000/cameras/lobby/presets \
  -H "Content-Type: application/json" \
  -d '{"name": "front-door"}'
```

### `POST /cameras/{id}/presets/{preset_token}/goto`

Recall a preset.

```bash
curl -X POST http://localhost:8000/cameras/lobby/presets/preset1/goto
```

## Docker

```bash
cp cameras.example.yaml cameras.yaml   # edit with your cameras
docker compose up --build
```

The container publishes port 8000 and mounts `cameras.yaml` read-only. Since
your cameras live on the local network, published ports on a bridge network
work in most setups; if your Docker host isolates bridge networks from the
LAN, switch to `network_mode: host` in `docker-compose.yml` instead.

## Architecture notes / phase 2

- `CameraManager` (`src/ptzctl/camera_manager.py`) owns all ONVIF state and
  is injected into routes via a FastAPI dependency
  (`src/ptzctl/dependencies.py`), so it's easy to add an auth dependency
  later without touching camera logic.
- No authentication is implemented yet — this is intentional for phase 1
  (LAN-only). Phase 2, which exposes cameras publicly, should add an auth
  dependency (e.g. API key or OAuth) layered onto the existing router.
