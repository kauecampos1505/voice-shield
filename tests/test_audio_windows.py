"""Testes de captura e janelamento de áudio."""

from __future__ import annotations

import numpy as np
import pytest

from voice_shield.audio import (
    AudioWindow,
    iter_windows,
    read_wav,
    resample_linear,
    write_wav,
)


def test_iter_windows_exact_count(sine_440):
    windows = list(iter_windows(sine_440))
    # 8 s / 4,04 s por janela = 2 janelas (a última preenchida com zeros).
    assert len(windows) == 2
    assert all(w.samples.size == 64_600 for w in windows)
    assert windows[0].index == 0
    assert windows[1].index == 1


def test_iter_windows_start_seconds(sine_440):
    windows = list(iter_windows(sine_440))
    assert windows[0].start_seconds == pytest.approx(0.0)
    assert windows[1].start_seconds == pytest.approx(64_600 / 16_000)


def test_iter_windows_overlap(sine_440):
    windows = list(iter_windows(sine_440, hop_samples=32_300))
    assert len(windows) == 4
    assert windows[1].start_seconds == pytest.approx(32_300 / 16_000)


def test_iter_windows_rejects_invalid():
    with pytest.raises(ValueError):
        list(iter_windows(np.zeros(100, dtype=np.float32), window_samples=0))


def test_window_rms_computed(window_sine):
    assert window_sine.rms == pytest.approx(0.5 / np.sqrt(2), rel=0.05)


def test_window_silence_detection(window_silence):
    assert window_silence.is_silence is True
    assert window_silence.rms == pytest.approx(0.0)


def test_window_not_silence(window_sine):
    assert window_sine.is_silence is False


def test_resample_identity(sine_440):
    out = resample_linear(sine_440, 16_000, 16_000)
    assert np.allclose(out, sine_440)


def test_resample_down_up(sine_440):
    down = resample_linear(sine_440, 16_000, 8_000)
    assert down.size == sine_440.size // 2
    up = resample_linear(down, 8_000, 16_000)
    assert up.size == sine_440.size
    # Um tom de 440 Hz sobrevive à ida e volta com correlação alta.
    assert np.corrcoef(up, sine_440)[0, 1] > 0.95


def test_wav_roundtrip(tmp_path, sine_440):
    path = tmp_path / "teste.wav"
    write_wav(path, sine_440)
    samples, rate = read_wav(path)
    assert rate == 16_000
    assert samples.size == sine_440.size
    assert np.allclose(samples, sine_440, atol=1 / 32767 + 1e-6)


def test_read_wav_missing_file(tmp_path):
    with pytest.raises(FileNotFoundError):
        read_wav(tmp_path / "inexistente.wav")


def test_audio_window_empty_is_silence():
    window = AudioWindow(samples=np.zeros(64_600, dtype=np.float32), index=0, start_seconds=0.0)
    assert window.is_silence is True
