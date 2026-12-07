"""Verificação de locutor (enrollment + comparação).

Implementação local e leve, baseada em um embedding espectral simples
(médias e desvios de energias log-mel por banda + estimativa de pitch).
**Não é biometria forense**: é um comparador de similaridade de voz para
uso como sinal adicional — por exemplo, "esta voz parece a mesma da amostra
cadastrada?". A decisão final é sempre humana.

Os embeddings ficam em ``~/.voice-shield/speakers.json`` (arquivo local,
nunca enviado a lugar nenhum) e podem ser apagados a qualquer momento.
O cadastro de voz de terceiros exige consentimento da pessoa.
"""

from __future__ import annotations

import json
import math
from dataclasses import dataclass
from pathlib import Path

import numpy as np


N_MEL_BANDS = 24
EMBEDDING_DIM = N_MEL_BANDS * 2 + 1  # média + desvio por banda + pitch


def _mel_filterbank(n_bands: int, n_fft: int, sample_rate: int) -> np.ndarray:
    """Banco de filtros mel triangulares (implementação própria, sem librosa)."""

    def hz_to_mel(hz: float) -> float:
        return 2595.0 * math.log10(1.0 + hz / 700.0)

    def mel_to_hz(mel: float) -> float:
        return 700.0 * (10.0 ** (mel / 2595.0) - 1.0)

    low_mel, high_mel = hz_to_mel(80.0), hz_to_mel(sample_rate / 2)
    points = np.linspace(low_mel, high_mel, n_bands + 2)
    freqs = np.array([mel_to_hz(m) for m in points])
    bins = np.floor((n_fft + 1) * freqs / sample_rate).astype(int)
    filters = np.zeros((n_bands, n_fft // 2 + 1))
    for m in range(1, n_bands + 1):
        f_left, f_center, f_right = bins[m - 1], bins[m], bins[m + 1]
        for k in range(f_left, f_center):
            filters[m - 1, k] = (k - f_left) / max(1, f_center - f_left)
        for k in range(f_center, f_right):
            filters[m - 1, k] = (f_right - k) / max(1, f_right - f_center)
    return filters


def compute_embedding(samples: np.ndarray, sample_rate: int = 16_000) -> np.ndarray:
    """Embedding espectral de um trecho de voz (vetor normalizado)."""
    x = np.asarray(samples, dtype=np.float64)
    if x.size == 0:
        return np.zeros(EMBEDDING_DIM, dtype=np.float64)
    frame = 512
    hop = 256
    n_fft = 1024
    filters = _mel_filterbank(N_MEL_BANDS, n_fft, sample_rate)
    window = np.hanning(frame)
    log_mels: list[np.ndarray] = []
    for start in range(0, max(1, x.size - frame + 1), hop):
        segment = x[start : start + frame] * window
        spectrum = np.abs(np.fft.rfft(segment, n=n_fft)) ** 2
        mel = filters @ spectrum
        log_mels.append(np.log10(mel + 1e-10))
    if not log_mels:
        return np.zeros(EMBEDDING_DIM, dtype=np.float64)
    mel_matrix = np.vstack(log_mels)
    mean = mel_matrix.mean(axis=0)
    std = mel_matrix.std(axis=0)
    # Estimativa simples de pitch via autocorrelação (80–400 Hz).
    autocorr = np.correlate(x - x.mean(), x - x.mean(), mode="full")[x.size - 1 :]
    min_lag = int(sample_rate / 400)
    max_lag = int(sample_rate / 80)
    region = autocorr[min_lag:max_lag]
    pitch = float(sample_rate / (np.argmax(region) + min_lag)) if region.size else 0.0
    embedding = np.concatenate([mean, std, [pitch / 400.0]])
    norm = float(np.linalg.norm(embedding))
    return embedding / norm if norm > 0 else embedding


def cosine_similarity(a: np.ndarray, b: np.ndarray) -> float:
    """Similaridade cosseno entre dois embeddings (0–1, maior = mais parecido)."""
    denom = float(np.linalg.norm(a) * np.linalg.norm(b))
    if denom == 0:
        return 0.0
    return float(np.clip(float(np.dot(a, b)) / denom, 0.0, 1.0))


@dataclass
class SpeakerProfile:
    """Perfil de um locutor cadastrado."""

    name: str
    embedding: np.ndarray
    samples_count: int

    def to_dict(self) -> dict:
        return {
            "name": self.name,
            "embedding": self.embedding.tolist(),
            "samples_count": self.samples_count,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "SpeakerProfile":
        return cls(
            name=data["name"],
            embedding=np.asarray(data["embedding"], dtype=np.float64),
            samples_count=int(data["samples_count"]),
        )


class SpeakerRegistry:
    """Cadastro local de locutores conhecidos (arquivo JSON local)."""

    def __init__(self, path: str | Path) -> None:
        self.path = Path(path)
        self.profiles: dict[str, SpeakerProfile] = {}
        self.load()

    def load(self) -> None:
        if self.path.exists():
            try:
                raw = json.loads(self.path.read_text(encoding="utf-8"))
                self.profiles = {
                    item["name"]: SpeakerProfile.from_dict(item) for item in raw.get("speakers", [])
                }
            except (json.JSONDecodeError, KeyError, ValueError):
                self.profiles = {}

    def save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        payload = {"speakers": [p.to_dict() for p in self.profiles.values()]}
        self.path.write_text(json.dumps(payload, indent=2), encoding="utf-8")

    def enroll(self, name: str, sample_sets: list[np.ndarray]) -> SpeakerProfile:
        """Cadastra (ou atualiza) um locutor a partir de amostras de voz.

        Recomenda-se ao menos 3 amostras de 2 segundos ou mais, gravadas em
        condições parecidas com as da chamada. O embedding final é a média
        dos embeddings das amostras.
        """
        if not sample_sets:
            raise ValueError("é necessário ao menos uma amostra de voz")
        embeddings = [compute_embedding(s) for s in sample_sets]
        mean_embedding = np.mean(embeddings, axis=0)
        norm = float(np.linalg.norm(mean_embedding))
        if norm > 0:
            mean_embedding = mean_embedding / norm
        profile = SpeakerProfile(
            name=name, embedding=mean_embedding, samples_count=len(sample_sets)
        )
        self.profiles[name] = profile
        self.save()
        return profile

    def verify(self, name: str, samples: np.ndarray, threshold: float = 0.75) -> dict:
        """Compara um trecho com o locutor cadastrado.

        Retorna ``{"match": bool, "similarity": float}``. ``match`` é apenas
        um sinal — não é prova de identidade.
        """
        profile = self.profiles.get(name)
        if profile is None:
            raise KeyError(f"locutor não cadastrado: {name}")
        similarity = cosine_similarity(profile.embedding, compute_embedding(samples))
        return {"match": similarity >= threshold, "similarity": similarity}

    def remove(self, name: str) -> bool:
        if name in self.profiles:
            del self.profiles[name]
            self.save()
            return True
        return False

    def list_names(self) -> list[str]:
        return sorted(self.profiles)
