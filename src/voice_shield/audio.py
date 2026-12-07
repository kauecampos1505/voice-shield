"""Captura e janelamento de áudio.

Fontes suportadas:

* :class:`MicrophoneSource` — microfone ou dispositivo de loopback do sistema
  (requer ``sounddevice``; opcional).
* :class:`WavFileSource` — arquivo WAV (biblioteca padrão, sem dependências).
* :func:`iter_windows` — divide um fluxo contínuo de amostras em janelas de
  tamanho fixo, com sobreposição opcional.

Toda a captura é local. Nenhum áudio é enviado para lugar nenhum.
"""

from __future__ import annotations

import wave
from dataclasses import dataclass
from pathlib import Path
from typing import Iterator

import numpy as np

from .config import DEFAULT_SAMPLE_RATE, DEFAULT_WINDOW_SAMPLES


@dataclass
class AudioWindow:
    """Uma janela de áudio pronta para análise."""

    samples: np.ndarray  # float32 mono @16 kHz, tamanho ``window_samples``
    index: int  # número sequencial da janela
    start_seconds: float  # instante de início no fluxo (s)
    rms: float = 0.0  # energia RMS da janela

    def __post_init__(self) -> None:
        if self.rms == 0.0 and self.samples.size:
            self.rms = float(np.sqrt(np.mean(self.samples.astype(np.float64) ** 2)))

    @property
    def is_silence(self) -> bool:
        """Silêncio prático: RMS abaixo de -50 dBFS."""
        return self.rms < 0.003


def iter_windows(
    samples: np.ndarray,
    window_samples: int = DEFAULT_WINDOW_SAMPLES,
    hop_samples: int | None = None,
    sample_rate: int = DEFAULT_SAMPLE_RATE,
) -> Iterator[AudioWindow]:
    """Divide ``samples`` em janelas consecutivas.

    Por padrão as janelas não se sobrepõem (``hop == window``). A última
    janela incompleta é preenchida com zeros (documentado no README).
    """
    hop = hop_samples if hop_samples is not None else window_samples
    if hop <= 0 or window_samples <= 0:
        raise ValueError("window_samples e hop_samples devem ser positivos")
    samples = np.asarray(samples, dtype=np.float32).reshape(-1)
    index = 0
    start = 0
    while start < samples.size:
        chunk = samples[start : start + window_samples]
        if chunk.size < window_samples:
            chunk = np.pad(chunk, (0, window_samples - chunk.size))
        yield AudioWindow(
            samples=chunk,
            index=index,
            start_seconds=start / sample_rate,
        )
        index += 1
        start += hop


def resample_linear(samples: np.ndarray, src_rate: int, dst_rate: int) -> np.ndarray:
    """Reamostragem linear simples (sem dependências externas).

    Suficiente para o pipeline de detecção; para qualidade de estúdio, use
    um reamostrador dedicado antes de alimentar o Voice Shield.
    """
    if src_rate == dst_rate:
        return np.asarray(samples, dtype=np.float32)
    if src_rate <= 0 or dst_rate <= 0:
        raise ValueError("taxas de amostragem devem ser positivas")
    duration = samples.size / src_rate
    n_out = max(1, int(round(duration * dst_rate)))
    x_old = np.linspace(0.0, duration, samples.size, endpoint=False)
    x_new = np.linspace(0.0, duration, n_out, endpoint=False)
    return np.interp(x_new, x_old, samples).astype(np.float32)


def read_wav(path: str | Path, target_rate: int = DEFAULT_SAMPLE_RATE) -> tuple[np.ndarray, int]:
    """Lê um WAV (mono ou estéreo, 8/16/24/32 bits) e devolve float32 mono.

    Retorna ``(amostras, taxa)`` com a taxa já convertida para ``target_rate``
    quando necessário. Arquivos MP3/OGG não são suportados diretamente —
    converta para WAV antes (ex.: ``ffmpeg -i entrada.mp3 -ar 16000 -ac 1 saida.wav``).
    """
    path = Path(path)
    if not path.exists():
        raise FileNotFoundError(f"arquivo não encontrado: {path}")
    with wave.open(str(path), "rb") as wf:
        channels = wf.getnchannels()
        width = wf.getsampwidth()
        rate = wf.getframerate()
        frames = wf.readframes(wf.getnframes())
    if width == 1:
        data = np.frombuffer(frames, dtype=np.uint8).astype(np.float32)
        data = (data - 128.0) / 128.0
    elif width == 2:
        data = np.frombuffer(frames, dtype=np.int16).astype(np.float32) / 32768.0
    elif width == 3:
        raw = np.frombuffer(frames, dtype=np.uint8).reshape(-1, 3)
        ints = (
            raw[:, 0].astype(np.int32)
            | (raw[:, 1].astype(np.int32) << 8)
            | (raw[:, 2].astype(np.int32) << 16)
        )
        ints = np.where(ints >= (1 << 23), ints - (1 << 24), ints)
        data = ints.astype(np.float32) / 8388608.0
    elif width == 4:
        data = np.frombuffer(frames, dtype=np.int32).astype(np.float32) / 2147483648.0
    else:
        raise ValueError(f"largura de amostra não suportada: {width} bytes")
    if channels > 1:
        data = data.reshape(-1, channels).mean(axis=1)
    if rate != target_rate:
        data = resample_linear(data, rate, target_rate)
    return np.asarray(data, dtype=np.float32), target_rate


def write_wav(
    path: str | Path, samples: np.ndarray, sample_rate: int = DEFAULT_SAMPLE_RATE
) -> None:
    """Escreve amostras float32 mono em um arquivo WAV 16 bits."""
    pcm = np.clip(np.asarray(samples, dtype=np.float32), -1.0, 1.0)
    pcm16 = np.clip(np.round(pcm * 32768.0), -32768, 32767).astype(np.int16)
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        wf.writeframes(pcm16.tobytes())


class MicrophoneSource:
    """Captura ao vivo do microfone ou de um dispositivo de loopback.

    Requer o pacote opcional ``sounddevice`` (e o PortAudio do sistema).
    No Linux, o loopback do sistema pode ser obtido com um monitor do
    PulseAudio/PipeWire (ex.: ``pactl``) ou com um cabo virtual; veja o
    README, seção "Capturando o áudio da chamada".
    """

    def __init__(
        self,
        device: int | str | None = None,
        sample_rate: int = DEFAULT_SAMPLE_RATE,
        window_samples: int = DEFAULT_WINDOW_SAMPLES,
    ) -> None:
        self.device = device
        self.sample_rate = sample_rate
        self.window_samples = window_samples
        self._stream = None
        self._buffer = np.zeros(0, dtype=np.float32)

    @staticmethod
    def list_devices() -> list[dict]:
        """Lista os dispositivos de entrada disponíveis."""
        try:
            import sounddevice as sd
        except ImportError as exc:  # pragma: no cover - depende do ambiente
            raise RuntimeError(
                "sounddevice não está instalado. Instale com: pip install voice-shield[microphone]"
            ) from exc
        return [
            {"index": i, "name": d["name"], "channels": d["max_input_channels"]}
            for i, d in enumerate(sd.query_devices())
            if d["max_input_channels"] > 0
        ]

    def __iter__(self) -> Iterator[AudioWindow]:
        try:
            import sounddevice as sd
        except ImportError as exc:
            raise RuntimeError(
                "sounddevice não está instalado. Instale com: pip install voice-shield[microphone]"
            ) from exc
        index = 0
        emitted = 0

        def callback(indata, _frames, _time, _status):  # noqa: ANN001, ANN202
            nonlocal index
            mono = np.asarray(indata, dtype=np.float32).reshape(-1)
            self._buffer = np.concatenate([self._buffer, mono])

        self._stream = sd.InputStream(
            device=self.device,
            channels=1,
            samplerate=self.sample_rate,
            dtype="float32",
            callback=callback,
        )
        with self._stream:
            while True:
                while self._buffer.size >= self.window_samples:
                    chunk = self._buffer[: self.window_samples]
                    self._buffer = self._buffer[self.window_samples :]
                    yield AudioWindow(
                        samples=chunk.copy(),
                        index=index,
                        start_seconds=emitted * self.window_samples / self.sample_rate,
                    )
                    index += 1
                    emitted += 1
                sd.sleep(100)

    def __enter__(self) -> "MicrophoneSource":
        return self

    def __exit__(self, *exc) -> None:  # noqa: ANN002
        if self._stream is not None:
            self._stream.close()
            self._stream = None
