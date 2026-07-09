import pytest


def test_list_cameras(client):
    resp = client.get("/cameras")
    assert resp.status_code == 200
    data = {c["id"]: c for c in resp.json()}
    assert data["cam1"]["online"] is True
    assert data["cam2"]["online"] is False
    assert data["cam1"]["name"] == "Camera One"


def test_status_online_camera(client):
    resp = client.get("/cameras/cam1/status")
    assert resp.status_code == 200
    body = resp.json()
    assert body["online"] is True
    assert body["position"] == {"pan": 0.0, "tilt": 0.0, "zoom": 0.0}


def test_status_offline_camera_returns_no_position(client):
    resp = client.get("/cameras/cam2/status")
    assert resp.status_code == 200
    body = resp.json()
    assert body["online"] is False
    assert body["position"] is None


def test_status_unknown_camera_404(client):
    resp = client.get("/cameras/nope/status")
    assert resp.status_code == 404
    assert "nope" in resp.json()["detail"]


def test_move_online_camera(client):
    resp = client.post(
        "/cameras/cam1/move", json={"pan": 0.5, "tilt": -0.5, "zoom": 0.1}
    )
    assert resp.status_code == 200
    assert resp.json() == {"ok": True}


def test_move_validates_range(client):
    resp = client.post(
        "/cameras/cam1/move", json={"pan": 2.0, "tilt": 0.0, "zoom": 0.0}
    )
    assert resp.status_code == 422


def test_move_offline_camera_503(client):
    resp = client.post(
        "/cameras/cam2/move", json={"pan": 0.1, "tilt": 0.0, "zoom": 0.0}
    )
    assert resp.status_code == 503
    assert "cam2" in resp.json()["detail"]


def test_move_unknown_camera_404(client):
    resp = client.post(
        "/cameras/nope/move", json={"pan": 0.1, "tilt": 0.0, "zoom": 0.0}
    )
    assert resp.status_code == 404


def test_stop(client):
    resp = client.post("/cameras/cam1/stop")
    assert resp.status_code == 200
    assert resp.json() == {"ok": True}


def test_stop_offline_503(client):
    resp = client.post("/cameras/cam2/stop")
    assert resp.status_code == 503


def test_goto_home(client):
    resp = client.post("/cameras/cam1/goto-home")
    assert resp.status_code == 200


def test_presets_lifecycle(client):
    resp = client.get("/cameras/cam1/presets")
    assert resp.status_code == 200
    assert resp.json() == []

    resp = client.post("/cameras/cam1/presets", json={"name": "front-door"})
    assert resp.status_code == 200
    body = resp.json()
    assert body["name"] == "front-door"
    token = body["token"]

    resp = client.get("/cameras/cam1/presets")
    assert resp.status_code == 200
    assert resp.json() == [{"token": token, "name": "front-door"}]

    resp = client.post(f"/cameras/cam1/presets/{token}/goto")
    assert resp.status_code == 200
    assert resp.json() == {"ok": True}


def test_presets_offline_camera_503(client):
    resp = client.get("/cameras/cam2/presets")
    assert resp.status_code == 503


def test_create_preset_validates_name(client):
    resp = client.post("/cameras/cam1/presets", json={"name": ""})
    assert resp.status_code == 422
