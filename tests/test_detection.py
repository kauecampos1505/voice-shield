"""Testes do detector de voz sintética (ONNX + fallback heurístico)."""

from __future__ import annotations

import pytest

from voice_shield.config import ShieldConfig
from voice_shield.detection import SpoofDetector, heuristic_spoof_score


def test_heuristic_score_range(sine_440, noise, silence):
    for samples in (sine_440, noise, silence):
        score = heuristic_spoof_score(samples)
        assert 0.0 <= score <= 100.0


def test_heuristic_silence_scores_zero(silence):
    assert heuristic_spoof_score(silence) == 0.0


def test_heuristic_noise_scores_higher_than_sine(sine_440, noise):
    # Ruído branco tem planura espectral alta; tom puro, baixa.
    assert heuristic_spoof_score(noise) > heuristic_spoof_score(sine_440)


def test_detector_falls_back_without_model(tmp_path):
    config = ShieldConfig(model_dir=tmp_path / "models", data_dir=tmp_path / "data")
    detector = SpoofDetector(config)
    backend = detector.load(download=False)
    assert backend == "heuristic"
    assert detector.backend == "heuristic"
    assert detector.model_available is False


def test_detector_scores_silence_window(tmp_path, window_silence):
    config = ShieldConfig(model_dir=tmp_path / "models", data_dir=tmp_path / "data")
    detector = SpoofDetector(config)
    detector.load(download=False)
    result = detector.score_window(window_silence)
    assert result.is_silence is True
    assert result.spoof_score == 0.0
    assert result.verdict == "silêncio"


def test_detector_heuristic_result_shape(tmp_path, window_sine):
    config = ShieldConfig(model_dir=tmp_path / "models", data_dir=tmp_path / "data")
    detector = SpoofDetector(config)
    detector.load(download=False)
    result = detector.score_window(window_sine)
    assert 0.0 <= result.spoof_score <= 100.0
    assert result.backend == "heuristic"
    assert result.confidence == "low"
    assert result.latency_ms >= 0.0
    assert result.verdict in ("real", "suspeito")


def test_detector_score_file_returns_one_result_per_window(tmp_path, sine_440):
    config = ShieldConfig(model_dir=tmp_path / "models", data_dir=tmp_path / "data")
    detector = SpoofDetector(config)
    detector.load(download=False)
    results = detector.score_file(sine_440)
    assert len(results) == 2
    assert [r.window_index for r in results] == [0, 1]


@pytest.mark.skipif(
    False, reason="placeholder removido — o teste tenta o download e pula se offline"
)
def test_detector_onnx_backend_scores_window(tmp_path, window_sine):
    config = ShieldConfig(model_dir=tmp_path / "models", data_dir=tmp_path / "data")
    detector = SpoofDetector(config)
    try:
        backend = detector.load(download=True)
    except Exception:  # noqa: BLE001 - sem rede no ambiente de teste
        pytest.skip("sem acesso ao Hugging Face para baixar o modelo")
    if backend != "onnx":
        pytest.skip("modelo ONNX indisponível neste ambiente")
    result = detector.score_window(window_sine)
    assert result.backend == "onnx"
    assert result.confidence == "high"
    assert 0.0 <= result.spoof_score <= 100.0
