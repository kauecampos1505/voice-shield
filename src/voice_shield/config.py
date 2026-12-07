"""Configuração central do Voice Shield.

Todos os valores têm padrões seguros e podem ser sobrescritos por variáveis
de ambiente (prefixo ``VOICE_SHIELD_``) ou pelo arquivo de configuração
``~/.voice-shield/config.json``. Nenhum valor aqui contém segredo.
"""

from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from pathlib import Path

DEFAULT_SAMPLE_RATE = 16_000
DEFAULT_WINDOW_SECONDS = 4.04  # 64.600 amostras — janela exigida pelo modelo AASIST-L
DEFAULT_WINDOW_SAMPLES = 64_600
DEFAULT_THRESHOLD = 50.0  # score de spoof 0-100 a partir do qual há alerta
DEFAULT_CONFIRM_WINDOWS = 2  # janelas consecutivas acima do limiar para alertar
DEFAULT_COOLDOWN_SECONDS = 30.0
DEFAULT_SPEAKER_THRESHOLD = 0.75  # similaridade cosseno mínima (0-1)

# Modelo padrão: AASIST-L (ONNX, licença MIT), hospedado no Hugging Face.
# Repositório: SpeechAntiSpoofingBenchmarks/AASIST-L
# Arquivo: aasist-l.onnx (766 KB). Entrada "wav" [batch, 64600] float32 @16 kHz.
# Saída "logits" [batch, 2]; índice 1 = bona fide (voz real).
DEFAULT_MODEL_REPO = "SpeechAntiSpoofingBenchmarks/AASIST-L"
DEFAULT_MODEL_FILE = "aasist-l.onnx"
DEFAULT_MODEL_URL = (
    "https://huggingface.co/SpeechAntiSpoofingBenchmarks/AASIST-L/resolve/main/aasist-l.onnx"
)


def _env_float(name: str, default: float) -> float:
    try:
        return float(os.environ.get(name, default))
    except ValueError:
        return default


def _env_int(name: str, default: int) -> int:
    try:
        return int(os.environ.get(name, default))
    except ValueError:
        return default


@dataclass
class ShieldConfig:
    """Configuração de uma sessão de monitoramento."""

    sample_rate: int = DEFAULT_SAMPLE_RATE
    window_seconds: float = DEFAULT_WINDOW_SECONDS
    window_samples: int = DEFAULT_WINDOW_SAMPLES
    threshold: float = field(
        default_factory=lambda: _env_float("VOICE_SHIELD_THRESHOLD", DEFAULT_THRESHOLD)
    )
    confirm_windows: int = field(
        default_factory=lambda: _env_int("VOICE_SHIELD_CONFIRM_WINDOWS", DEFAULT_CONFIRM_WINDOWS)
    )
    cooldown_seconds: float = field(
        default_factory=lambda: _env_float("VOICE_SHIELD_COOLDOWN", DEFAULT_COOLDOWN_SECONDS)
    )
    speaker_threshold: float = field(
        default_factory=lambda: _env_float(
            "VOICE_SHIELD_SPEAKER_THRESHOLD", DEFAULT_SPEAKER_THRESHOLD
        )
    )
    model_repo: str = DEFAULT_MODEL_REPO
    model_file: str = DEFAULT_MODEL_FILE
    model_url: str = DEFAULT_MODEL_URL
    model_dir: Path = field(default_factory=lambda: Path.home() / ".voice-shield" / "models")
    data_dir: Path = field(default_factory=lambda: Path.home() / ".voice-shield")
    dashboard_host: str = "127.0.0.1"
    dashboard_port: int = 8765

    @property
    def model_path(self) -> Path:
        return self.model_dir / self.model_file

    @property
    def log_path(self) -> Path:
        return self.data_dir / "events.jsonl"

    @property
    def speakers_path(self) -> Path:
        return self.data_dir / "speakers.json"

    @classmethod
    def from_file(cls, path: str | Path) -> "ShieldConfig":
        """Carrega a configuração de um arquivo JSON (chaves opcionais)."""
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        known = {f.name for f in cls.__dataclass_fields__.values()}
        filtered = {k: v for k, v in data.items() if k in known}
        for key in ("model_dir", "data_dir"):
            if key in filtered:
                filtered[key] = Path(filtered[key])
        return cls(**filtered)

    def ensure_dirs(self) -> None:
        self.model_dir.mkdir(parents=True, exist_ok=True)
        self.data_dir.mkdir(parents=True, exist_ok=True)
