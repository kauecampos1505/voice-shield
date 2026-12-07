"""Dashboard web local do Voice Shield (biblioteca padrão apenas).

Serve:

* ``/`` — dashboard em tempo real (score, gráfico, histórico de alertas,
  configuração de limiar), em pt-BR.
* ``/obs`` — página de dock para o OBS (browser source), mostrando apenas
  o status atual e o último alerta.
* ``/logo.png`` — logotipo do projeto.
* ``/api/status`` — JSON com o estado do motor de alertas.
* ``/api/events`` — Server-Sent Events com os eventos em tempo real.
* ``/api/config`` — GET/POST do limiar de alerta.

O servidor escuta apenas em ``127.0.0.1`` por padrão: o dashboard é local
e nada é exposto na rede.
"""

from __future__ import annotations

import json
import queue
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

from .alerts import AlertEngine
from .config import ShieldConfig

STATIC_DIR = Path(__file__).resolve().parent / "static"
ASSETS_DIR = Path(__file__).resolve().parent.parent.parent / "assets"


class DashboardState:
    """Estado compartilhado entre o motor de monitoramento e o servidor."""

    def __init__(self, engine: AlertEngine, config: ShieldConfig) -> None:
        self.engine = engine
        self.config = config
        self.backend = "heuristic"
        self.current_score: float = 0.0
        self.current_verdict: str = "aguardando áudio"
        self.last_latency_ms: float = 0.0
        self.running = False
        self._subscribers: list[queue.Queue] = []
        self._lock = threading.Lock()

    def publish(self, event: dict) -> None:
        with self._lock:
            for sub in list(self._subscribers):
                sub.put(event)

    def subscribe(self) -> queue.Queue:
        q: queue.Queue = queue.Queue()
        with self._lock:
            self._subscribers.append(q)
        return q

    def unsubscribe(self, q: queue.Queue) -> None:
        with self._lock:
            if q in self._subscribers:
                self._subscribers.remove(q)

    def status_dict(self) -> dict:
        status = self.engine.status()
        status.update(
            {
                "backend": self.backend,
                "current_score": round(self.current_score, 2),
                "current_verdict": self.current_verdict,
                "last_latency_ms": round(self.last_latency_ms, 2),
                "running": self.running,
            }
        )
        return status


def _read_static(name: str) -> bytes:
    return (STATIC_DIR / name).read_bytes()


def make_handler(state: DashboardState):
    class Handler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def log_message(self, *args):  # noqa: ANN002, ANN202 - silencia logs de acesso
            pass

        def _send_bytes(self, data: bytes, content_type: str, status: int = 200) -> None:
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def _send_json(self, payload: dict, status: int = 200) -> None:
            self._send_bytes(
                json.dumps(payload, ensure_ascii=False).encode("utf-8"),
                "application/json; charset=utf-8",
                status,
            )

        def do_GET(self):  # noqa: N802 - nome exigido por BaseHTTPRequestHandler
            parsed = urlparse(self.path)
            if parsed.path in ("/", "/index.html"):
                self._send_bytes(_read_static("dashboard.html"), "text/html; charset=utf-8")
            elif parsed.path == "/obs":
                self._send_bytes(_read_static("obs_dock.html"), "text/html; charset=utf-8")
            elif parsed.path == "/logo.png":
                logo = ASSETS_DIR / "logo.png"
                if logo.exists():
                    self._send_bytes(logo.read_bytes(), "image/png")
                else:
                    self._send_json({"error": "logo não encontrado"}, status=404)
            elif parsed.path == "/api/status":
                self._send_json(state.status_dict())
            elif parsed.path == "/api/events":
                self._handle_sse()
            else:
                self._send_json({"error": "rota não encontrada"}, status=404)

        def _handle_sse(self) -> None:
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream")
            self.send_header("Cache-Control", "no-cache")
            self.send_header("Connection", "keep-alive")
            self.end_headers()
            sub = state.subscribe()
            try:
                self.wfile.write(b": conectado\n\n")
                self.wfile.flush()
                while True:
                    event = sub.get(timeout=15)
                    payload = f"data: {json.dumps(event, ensure_ascii=False)}\n\n".encode("utf-8")
                    self.wfile.write(payload)
                    self.wfile.flush()
            except (BrokenPipeError, ConnectionResetError, queue.Empty):
                pass
            finally:
                state.unsubscribe(sub)

        def do_POST(self):  # noqa: N802 - nome exigido por BaseHTTPRequestHandler
            parsed = urlparse(self.path)
            if parsed.path != "/api/config":
                self._send_json({"error": "rota não encontrada"}, status=404)
                return
            length = int(self.headers.get("Content-Length", 0) or 0)
            try:
                payload = json.loads(self.rfile.read(length) or b"{}")
            except json.JSONDecodeError:
                self._send_json({"error": "JSON inválido"}, status=400)
                return
            threshold = payload.get("threshold")
            if threshold is not None:
                try:
                    value = float(threshold)
                except (TypeError, ValueError):
                    self._send_json({"error": "threshold deve ser um número"}, status=400)
                    return
                if not 0.0 <= value <= 100.0:
                    self._send_json({"error": "threshold deve estar entre 0 e 100"}, status=400)
                    return
                state.engine.threshold = value
            self._send_json(state.status_dict())

    return Handler


def serve(
    state: DashboardState, host: str | None = None, port: int | None = None
) -> ThreadingHTTPServer:
    """Sobe o servidor do dashboard em uma thread separada e o devolve."""
    host = host or state.config.dashboard_host
    port = port if port is not None else state.config.dashboard_port
    server = ThreadingHTTPServer((host, port), make_handler(state))
    thread = threading.Thread(
        target=server.serve_forever, daemon=True, name="voice-shield-dashboard"
    )
    thread.start()
    return server
