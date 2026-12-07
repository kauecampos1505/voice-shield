"""Fixtures compartilhadas dos testes do Voice Shield."""

from __future__ import annotations

import numpy as np
import pytest

from voice_shield.audio import AudioWindow

SAMPLE_RATE = 16_000


@pytest.fixture
def sine_440() -> np.ndarray:
    """Tom senoidal de 440 Hz, 8 s @16 kHz."""
    t = np.arange(SAMPLE_RATE * 8, dtype=np.float64) / SAMPLE_RATE
    return (0.5 * np.sin(2 * np.pi * 440 * t)).astype(np.float32)


@pytest.fixture
def noise() -> np.ndarray:
    rng = np.random.default_rng(42)
    return (0.3 * rng.standard_normal(SAMPLE_RATE * 8)).astype(np.float32)


@pytest.fixture
def silence() -> np.ndarray:
    return np.zeros(SAMPLE_RATE * 8, dtype=np.float32)


@pytest.fixture
def window_sine(sine_440: np.ndarray) -> AudioWindow:
    return AudioWindow(samples=sine_440[:64_600].copy(), index=0, start_seconds=0.0)


@pytest.fixture
def window_silence(silence: np.ndarray) -> AudioWindow:
    return AudioWindow(samples=silence[:64_600].copy(), index=0, start_seconds=0.0)
