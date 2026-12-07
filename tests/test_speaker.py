"""Testes de verificação de locutor (enrollment + comparação)."""

from __future__ import annotations

import numpy as np
import pytest

from voice_shield.speaker import (
    SpeakerRegistry,
    compute_embedding,
    cosine_similarity,
)


def _voice_like(freq: float, seconds: float = 4.0, seed: int = 0) -> np.ndarray:
    """Sinal sintético parecido com voz: harmônicos + leve modulação."""
    rng = np.random.default_rng(seed)
    t = np.arange(int(16_000 * seconds), dtype=np.float64) / 16_000
    signal = (
        0.4 * np.sin(2 * np.pi * freq * t)
        + 0.2 * np.sin(2 * np.pi * 2 * freq * t)
        + 0.1 * np.sin(2 * np.pi * 3 * freq * t)
    )
    signal *= 0.7 + 0.3 * np.sin(2 * np.pi * 3 * t)  # modulação de amplitude
    signal += 0.02 * rng.standard_normal(t.size)
    return signal.astype(np.float32)


def test_embedding_shape_and_normalized():
    emb = compute_embedding(_voice_like(120.0))
    assert emb.size == 49  # 24 bandas * 2 + pitch
    assert float(np.linalg.norm(emb)) == pytest.approx(1.0, abs=1e-6)


def test_embedding_empty_returns_zeros():
    emb = compute_embedding(np.zeros(0, dtype=np.float32))
    assert np.all(emb == 0.0)


def test_cosine_similarity_identical_is_one():
    emb = compute_embedding(_voice_like(120.0))
    assert cosine_similarity(emb, emb) == pytest.approx(1.0)


def test_cosine_similarity_different_signals_lower():
    a = compute_embedding(_voice_like(120.0))
    b = compute_embedding(_voice_like(300.0))
    assert cosine_similarity(a, b) < cosine_similarity(a, a)


def test_enroll_and_verify_same_voice(tmp_path):
    registry = SpeakerRegistry(tmp_path / "speakers.json")
    samples = [_voice_like(120.0, seed=s) for s in (1, 2, 3)]
    registry.enroll("Maria", samples)
    outcome = registry.verify("Maria", _voice_like(120.0, seed=4))
    assert outcome["similarity"] > 0.9
    assert outcome["match"] is True


def test_verify_different_voice_does_not_match(tmp_path):
    registry = SpeakerRegistry(tmp_path / "speakers.json")
    registry.enroll("Maria", [_voice_like(120.0, seed=s) for s in (1, 2, 3)])
    outcome = registry.verify("Maria", _voice_like(300.0, seed=9))
    assert outcome["match"] is False


def test_verify_unknown_speaker_raises(tmp_path):
    registry = SpeakerRegistry(tmp_path / "speakers.json")
    with pytest.raises(KeyError):
        registry.verify("Desconhecido", _voice_like(120.0))


def test_enroll_requires_samples(tmp_path):
    registry = SpeakerRegistry(tmp_path / "speakers.json")
    with pytest.raises(ValueError):
        registry.enroll("Maria", [])


def test_registry_persists_to_disk(tmp_path):
    path = tmp_path / "speakers.json"
    registry = SpeakerRegistry(path)
    registry.enroll("Maria", [_voice_like(120.0, seed=1)])
    reloaded = SpeakerRegistry(path)
    assert "Maria" in reloaded.list_names()
    assert reloaded.profiles["Maria"].samples_count == 1


def test_registry_remove(tmp_path):
    registry = SpeakerRegistry(tmp_path / "speakers.json")
    registry.enroll("Maria", [_voice_like(120.0, seed=1)])
    assert registry.remove("Maria") is True
    assert registry.remove("Maria") is False
    assert registry.list_names() == []
