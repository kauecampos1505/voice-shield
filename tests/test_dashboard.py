"""Testes do dashboard web local (rotas HTTP + API)."""

from __future__ import annotations

import json
import urllib.request

import pytest

from voice_shield.alerts import AlertEngine
from voice_shield.config import ShieldConfig
from voice_shield.dashboard import DashboardState, serve
from voice_shield.detection import DetectionResult


@pytest.fixture
def live_dashboard(tmp_path):
    config = ShieldConfig(data_dir=tmp_path / "data", model_dir=tmp_path / "models")
    engine = AlertEngine(config)
    state = DashboardState(engine, config)
    state.backend = "heuristic"
    state.running = True
    server = serve(state, host="127.0.0.1", port=0)
    port = server.server_address[1]
    yield f"http://127.0.0.1:{port}", state, engine
    server.shutdown()
    server.server_close()


def _get(base: str, path: str):
    with urllib.request.urlopen(base + path, timeout=5) as resp:
        return resp.status, resp.read()


def test_dashboard_home_returns_html(live_dashboard):
    base, _state, _engine = live_dashboard
    status, body = _get(base, "/")
    assert status == 200
    assert b"Voice Shield" in body
    assert b"score" in body.lower()


def test_obs_dock_returns_html(live_dashboard):
    base, _state, _engine = live_dashboard
    status, body = _get(base, "/obs")
    assert status == 200
    assert b"Voice Shield" in body


def test_api_status_json(live_dashboard):
    base, _state, _engine = live_dashboard
    status, body = _get(base, "/api/status")
    assert status == 200
    payload = json.loads(body)
    assert payload["backend"] == "heuristic"
    assert payload["running"] is True
    assert payload["threshold"] == 50.0
    assert "results_count" in payload


def test_api_status_reflects_processed_results(live_dashboard):
    base, state, engine = live_dashboard
    engine.process(
        DetectionResult(
            window_index=0, spoof_score=42.0, backend="heuristic", confidence="low", latency_ms=2.0
        )
    )
    state.current_score = 42.0
    _status, body = _get(base, "/api/status")
    payload = json.loads(body)
    assert payload["results_count"] == 1
    assert payload["current_score"] == 42.0
    assert payload["max_score"] == 42.0


def test_api_config_updates_threshold(live_dashboard):
    base, _state, engine = live_dashboard
    req = urllib.request.Request(
        base + "/api/config",
        data=json.dumps({"threshold": 70}).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=5) as resp:
        payload = json.loads(resp.read())
    assert resp.status == 200
    assert payload["threshold"] == 70.0
    assert engine.threshold == 70.0


def test_api_config_rejects_invalid_threshold(live_dashboard):
    base, _state, _engine = live_dashboard
    req = urllib.request.Request(
        base + "/api/config",
        data=json.dumps({"threshold": 150}).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with pytest.raises(urllib.error.HTTPError) as exc_info:
        urllib.request.urlopen(req, timeout=5)
    assert exc_info.value.code == 400


def test_unknown_route_returns_404(live_dashboard):
    base, _state, _engine = live_dashboard
    with pytest.raises(urllib.error.HTTPError) as exc_info:
        urllib.request.urlopen(base + "/rota-inexistente", timeout=5)
    assert exc_info.value.code == 404
