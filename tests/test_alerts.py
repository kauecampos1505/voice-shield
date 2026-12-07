"""Testes do motor de alertas."""

from __future__ import annotations


from voice_shield.alerts import AlertEngine
from voice_shield.config import ShieldConfig
from voice_shield.detection import DetectionResult


def _result(index: int, score: float, silence: bool = False) -> DetectionResult:
    return DetectionResult(
        window_index=index,
        spoof_score=score,
        backend="heuristic",
        confidence="low",
        latency_ms=1.0,
        is_silence=silence,
    )


def _engine(tmp_path, **overrides) -> AlertEngine:
    config = ShieldConfig(data_dir=tmp_path / "data", model_dir=tmp_path / "models")
    for key, value in overrides.items():
        setattr(config, key, value)
    return AlertEngine(config)


def test_no_alert_below_threshold(tmp_path):
    engine = _engine(tmp_path)
    assert engine.process(_result(0, 10.0)) is None
    assert engine.alerts_count == 0


def test_alert_after_confirm_windows(tmp_path):
    engine = _engine(tmp_path, confirm_windows=2)
    assert engine.process(_result(0, 90.0)) is None  # 1ª janela: só confirma
    alert = engine.process(_result(1, 95.0))  # 2ª janela: alerta
    assert alert is not None
    assert alert.kind == "alert"
    assert alert.spoof_score == 95.0
    assert engine.alerts_count == 1


def test_single_window_above_does_not_alert_with_confirm_2(tmp_path):
    engine = _engine(tmp_path, confirm_windows=2)
    engine.process(_result(0, 90.0))
    engine.process(_result(1, 10.0))  # quebra a sequência
    assert engine.alerts_count == 0


def test_cooldown_blocks_second_alert(tmp_path):
    engine = _engine(tmp_path, confirm_windows=1, cooldown_seconds=60.0)
    assert engine.process(_result(0, 90.0)) is not None
    assert engine.process(_result(1, 90.0)) is None  # dentro do cooldown
    assert engine.alerts_count == 1


def test_silence_resets_confirmation(tmp_path):
    engine = _engine(tmp_path, confirm_windows=2)
    engine.process(_result(0, 90.0))
    engine.process(_result(1, 0.0, silence=True))
    engine.process(_result(2, 90.0))
    assert engine.alerts_count == 0


def test_status_counts(tmp_path):
    engine = _engine(tmp_path, confirm_windows=1, cooldown_seconds=0.0)
    engine.process(_result(0, 10.0))
    engine.process(_result(1, 90.0))
    status = engine.status()
    assert status["results_count"] == 2
    assert status["alerts_count"] == 1
    assert status["max_score"] == 90.0
    assert len(status["last_events"]) == 3  # 2 resultados + 1 alerta


def test_events_logged_to_disk(tmp_path):
    engine = _engine(tmp_path)
    engine.process(_result(0, 10.0))
    log = tmp_path / "data" / "events.jsonl"
    assert log.exists()
    assert "spoof_score" in log.read_text(encoding="utf-8")
