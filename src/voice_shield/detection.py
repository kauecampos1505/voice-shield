"""Detecção de voz sintética/clonada (anti-spoofing).

Dois backends:

* ``onnx`` — modelo AASIST-L (ONNX, licença MIT), baixado uma única vez do
  Hugging Face na primeira execução. Entrada: 64.600 amostras @16 kHz
  (~4,04 s). Saída: 2 logits; o índice 1 é *bona fide* (voz real). O score
  de spoof é a probabilidade softmax da classe 0, em 0–100.
* ``heuristic`` — fallback sem modelo: VAD por energia + planura espectral
  + taxa de cruzamento por zero. **É apenas um indicativo** e seus
  resultados são sempre marcados como ``backend="heuristic"`` e
  ``confidence="low"``. Nunca é apresentado como saída do modelo.

O detector nunca afirma certeza absoluta: o resultado é um score de risco
que deve ser combinado com outras verificações (ver README, "Limitações").
"""

from __future__ import annotations

import urllib.request
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from .audio import AudioWindow
from .config import ShieldConfig

MODEL_INPUT_SAMPLES = 64_600
MODEL_SAMPLE_RATE = 16_000


@dataclass
class DetectionResult:
    """Resultado da análise de uma janela de áudio."""

    window_index: int
    spoof_score: float  # 0–100; maior = mais parecido com voz sintética
    backend: str  # "onnx" ou "heuristic"
    confidence: str  # "high" (modelo) ou "low" (heurística)
    latency_ms: float
    is_silence: bool = False

    @property
    def verdict(self) -> str:
        """Rótulo legível: 'real', 'suspeito' ou 'silêncio'."""
        if self.is_silence:
            return "silêncio"
        return "suspeito" if self.spoof_score >= 50.0 else "real"


def _softmax(logits: np.ndarray) -> np.ndarray:
    shifted = logits - np.max(logits)
    exp = np.exp(shifted)
    return exp / exp.sum()


def heuristic_spoof_score(samples: np.ndarray) -> float:
    """Heurística de fallback (sem modelo): 0–100.

    Combina três sinais fracos, cada um insuficiente sozinho:

    * planura espectral alta (ruído/artefatos de síntese tendem a espectros
      mais "planos" que a fala natural);
    * taxa de cruzamento por zero fora da faixa típica da fala;
    * energia concentrada em poucas bandas.

    O valor é apenas um indicativo. Não use para decisões automáticas.
    """
    x = np.asarray(samples, dtype=np.float64)
    if x.size == 0 or float(np.sqrt(np.mean(x**2))) < 1e-6:
        return 0.0
    spectrum = np.abs(np.fft.rfft(x * np.hanning(x.size))) + 1e-12
    geo_mean = float(np.exp(np.mean(np.log(spectrum))))
    arith_mean = float(np.mean(spectrum))
    flatness = geo_mean / arith_mean  # 0..1; 1 = ruído branco
    zcr = float(np.mean(np.abs(np.diff(np.signbit(x)))))  # 0..1
    # Fala natural típica: flatness ~0.05–0.3, ZCR ~0.05–0.25.
    flatness_term = max(0.0, (flatness - 0.25) / 0.55)
    zcr_term = max(0.0, abs(zcr - 0.15) - 0.10) / 0.35
    energy = spectrum**2
    top5 = float(np.sort(energy)[-5:].sum() / (energy.sum() + 1e-12))
    concentration_term = max(0.0, (top5 - 0.55) / 0.45)
    score = 100.0 * (0.5 * flatness_term + 0.3 * zcr_term + 0.2 * concentration_term)
    return float(min(100.0, max(0.0, score)))


class SpoofDetector:
    """Detector de voz sintética com backend ONNX e fallback heurístico."""

    def __init__(self, config: ShieldConfig | None = None) -> None:
        self.config = config or ShieldConfig()
        self.backend = "heuristic"
        self._session = None
        self._input_name = "wav"

    @property
    def model_available(self) -> bool:
        return self._session is not None

    def load(self, download: bool = True) -> str:
        """Carrega o modelo ONNX; sem ele, usa o fallback heurístico.

        Retorna o backend ativo: ``"onnx"`` ou ``"heuristic"``.
        """
        self.config.ensure_dirs()
        path = self.config.model_path
        if not path.exists() and download:
            path = self.download_model()
        if path.exists():
            try:
                import onnxruntime as ort

                self._session = ort.InferenceSession(str(path), providers=["CPUExecutionProvider"])
                self._input_name = self._session.get_inputs()[0].name
                self.backend = "onnx"
                return "onnx"
            except Exception as exc:  # noqa: BLE001 - qualquer falha vira fallback
                self._session = None
                self.backend = "heuristic"
                self._load_error = str(exc)  # type: ignore[attr-defined]
        self.backend = "heuristic"
        return "heuristic"

    def download_model(self) -> Path:
        """Baixa o ONNX do AASIST-L do Hugging Face (primeira execução)."""
        self.config.ensure_dirs()
        dest = self.config.model_path
        if dest.exists():
            return dest
        try:
            from huggingface_hub import hf_hub_download

            downloaded = hf_hub_download(
                self.config.model_repo, self.config.model_file, local_dir=str(self.config.model_dir)
            )
            return Path(downloaded)
        except Exception:
            # Fallback sem huggingface_hub: download direto do resolve URL.
            tmp = dest.with_suffix(".onnx.tmp")
            urllib.request.urlretrieve(self.config.model_url, tmp)  # noqa: S310
            tmp.replace(dest)
            return dest

    def _prepare(self, window: AudioWindow) -> np.ndarray:
        samples = np.asarray(window.samples, dtype=np.float32).reshape(-1)
        if samples.size < MODEL_INPUT_SAMPLES:
            samples = np.pad(samples, (0, MODEL_INPUT_SAMPLES - samples.size))
        elif samples.size > MODEL_INPUT_SAMPLES:
            samples = samples[:MODEL_INPUT_SAMPLES]
        return samples[None, :]

    def score_window(self, window: AudioWindow) -> DetectionResult:
        """Analisa uma janela e devolve o score de spoof (0–100)."""
        import time

        started = time.perf_counter()
        if window.is_silence:
            return DetectionResult(
                window_index=window.index,
                spoof_score=0.0,
                backend=self.backend,
                confidence="low",
                latency_ms=(time.perf_counter() - started) * 1000,
                is_silence=True,
            )
        if self._session is not None:
            logits = np.asarray(
                self._session.run(None, {self._input_name: self._prepare(window)})[0],
                dtype=np.float64,
            )[0]
            probs = _softmax(logits)
            # Índice 0 = spoof, índice 1 = bona fide (ver model card AASIST-L).
            spoof = float(probs[0] * 100.0)
            confidence = "high"
        else:
            spoof = heuristic_spoof_score(window.samples)
            confidence = "low"
        return DetectionResult(
            window_index=window.index,
            spoof_score=spoof,
            backend=self.backend,
            confidence=confidence,
            latency_ms=(time.perf_counter() - started) * 1000,
        )

    def score_file(self, samples: np.ndarray) -> list[DetectionResult]:
        """Analisa um array de amostras, janela por janela."""
        from .audio import iter_windows

        return [self.score_window(w) for w in iter_windows(samples)]
