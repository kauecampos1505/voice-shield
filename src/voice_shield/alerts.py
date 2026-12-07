"""Motor de alertas do Voice Shield.

Regras:

* Uma janela só vira alerta depois de ``confirm_windows`` janelas
  consecutivas acima do limiar (evita falsos positivos de um pico isolado).
* Após um alerta, há um ``cooldown`` antes do próximo alerta.
* Janelas de silêncio não contam para confirmação nem disparam alertas.
* Todo evento é registrado em ``events.jsonl`` (JSON por linha, local) e
  mantido em memória para o dashboard.

Um alerta é um **sinal de risco**, não uma prova de fraude.
"""

from __future__ import annotations

import json
import time
from dataclasses import dataclass
from typing import Any

from .config import ShieldConfig
from .detection import DetectionResult


@dataclass
class AlertEvent:
    """Um evento registrado pelo motor (resultado ou alerta)."""

    kind: str  # "result" | "alert" | "info"
    timestamp: float
    window_index: int
    spoof_score: float
    backend: str
    message: str = ""
    latency_ms: float = 0.0

    def to_dict(self) -> dict[str, Any]:
        return {
            "kind": self.kind,
            "timestamp": self.timestamp,
            "window_index": self.window_index,
            "spoof_score": round(self.spoof_score, 2),
            "backend": self.backend,
            "message": self.message,
            "latency_ms": round(self.latency_ms, 2),
        }


class AlertEngine:
    """Avalia resultados de detecção e emite alertas com confirmação."""

    def __init__(self, config: ShieldConfig | None = None) -> None:
        self.config = config or ShieldConfig()
        self.threshold = self.config.threshold
        self.confirm_windows = max(1, self.config.confirm_windows)
        self.cooldown_seconds = self.config.cooldown_seconds
        self._consecutive = 0
        self._last_alert_at = 0.0
        self._events: list[AlertEvent] = []
        self._alerts_count = 0
        self._results_count = 0
        self._max_score = 0.0

    @property
    def events(self) -> list[AlertEvent]:
        return list(self._events)

    @property
    def alerts_count(self) -> int:
        return self._alerts_count

    @property
    def results_count(self) -> int:
        return self._results_count

    @property
    def max_score(self) -> float:
        return self._max_score

    def _log(self, event: AlertEvent) -> None:
        self._events.append(event)
        if len(self._events) > 500:
            self._events = self._events[-500:]
        try:
            self.config.ensure_dirs()
            with self.config.log_path.open("a", encoding="utf-8") as fh:
                fh.write(json.dumps(event.to_dict(), ensure_ascii=False) + "\n")
        except OSError:
            pass  # log em disco é best-effort; o evento segue em memória

    def process(self, result: DetectionResult) -> AlertEvent | None:
        """Processa um resultado; retorna o alerta emitido, ou ``None``."""
        now = time.time()
        self._results_count += 1
        self._max_score = max(self._max_score, result.spoof_score)
        event = AlertEvent(
            kind="result",
            timestamp=now,
            window_index=result.window_index,
            spoof_score=result.spoof_score,
            backend=result.backend,
            latency_ms=result.latency_ms,
        )
        self._log(event)
        if result.is_silence:
            self._consecutive = 0
            return None
        if result.spoof_score >= self.threshold:
            self._consecutive += 1
        else:
            self._consecutive = 0
        if self._consecutive < self.confirm_windows:
            return None
        if now - self._last_alert_at < self.cooldown_seconds:
            return None
        self._consecutive = 0
        self._last_alert_at = now
        self._alerts_count += 1
        alert = AlertEvent(
            kind="alert",
            timestamp=now,
            window_index=result.window_index,
            spoof_score=result.spoof_score,
            backend=result.backend,
            message=(
                f"Voz suspeita detectada (score {result.spoof_score:.0f}/100, "
                f"backend {result.backend}). Verifique a identidade do locutor "
                "por outro canal antes de confiar."
            ),
            latency_ms=result.latency_ms,
        )
        self._log(alert)
        return alert

    def status(self) -> dict[str, Any]:
        """Resumo do estado atual, para o dashboard e a API."""
        return {
            "threshold": self.threshold,
            "confirm_windows": self.confirm_windows,
            "cooldown_seconds": self.cooldown_seconds,
            "results_count": self._results_count,
            "alerts_count": self._alerts_count,
            "max_score": round(self._max_score, 2),
            "consecutive_above": self._consecutive,
            "last_events": [e.to_dict() for e in self._events[-20:]],
        }
