"""Gerador de áudios de teste para o Voice Shield.

Gera arquivos WAV sintéticos em ``examples/`` para demonstrar o fluxo
completo sem microfone:

* ``tone_440hz.wav`` — tom senoidal puro de 440 Hz (8 s).
* ``tone_sweep.wav`` — varredura senoidal de 200 Hz a 2 kHz (8 s).
* ``noise.wav`` — ruído branco (8 s).
* ``silence.wav`` — silêncio (8 s).

Uso:

    python examples/generate_test_audio.py

Estes áudios são sintéticos e servem apenas para testar o pipeline
(janelas, score, alertas). Eles NÃO representam voz real nem voz clonada.
"""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from voice_shield.audio import write_wav  # noqa: E402

SAMPLE_RATE = 16_000
DURATION = 8.0


def sine(freq: float, duration: float = DURATION) -> np.ndarray:
    t = np.arange(int(SAMPLE_RATE * duration), dtype=np.float64) / SAMPLE_RATE
    return (0.5 * np.sin(2 * np.pi * freq * t)).astype(np.float32)


def sweep(f0: float, f1: float, duration: float = DURATION) -> np.ndarray:
    t = np.arange(int(SAMPLE_RATE * duration), dtype=np.float64) / SAMPLE_RATE
    phase = 2 * np.pi * (f0 * t + (f1 - f0) * t**2 / (2 * duration))
    return (0.5 * np.sin(phase)).astype(np.float32)


def noise(duration: float = DURATION, seed: int = 42) -> np.ndarray:
    rng = np.random.default_rng(seed)
    return (0.3 * rng.standard_normal(int(SAMPLE_RATE * duration))).astype(np.float32)


def main() -> None:
    out_dir = Path(__file__).resolve().parent
    files = {
        "tone_440hz.wav": sine(440.0),
        "tone_sweep.wav": sweep(200.0, 2000.0),
        "noise.wav": noise(),
        "silence.wav": np.zeros(int(SAMPLE_RATE * DURATION), dtype=np.float32),
    }
    for name, samples in files.items():
        path = out_dir / name
        write_wav(path, samples, SAMPLE_RATE)
        print(f"gerado: {path} ({len(samples) / SAMPLE_RATE:.1f} s)")


if __name__ == "__main__":
    main()
