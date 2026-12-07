"""Interface de linha de comando do Voice Shield.

Uso:

    voice-shield monitor [--device 1] [--threshold 50] [--port 8765]
    voice-shield file audio.wav [--threshold 50]
    voice-shield download-model
    voice-shield enroll --name "Maria" --files a.wav b.wav c.wav
    voice-shield verify --name "Maria" audio.wav
    voice-shield speakers [--remove NOME]
    voice-shield devices

Todo o processamento é local. Nenhum áudio sai da máquina.
"""

from __future__ import annotations

import argparse
import json
import sys
import time


from . import __version__
from .alerts import AlertEngine
from .audio import MicrophoneSource, read_wav
from .config import ShieldConfig
from .dashboard import DashboardState, serve
from .detection import SpoofDetector
from .speaker import SpeakerRegistry


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="voice-shield",
        description="Detector open-source de voz clonada (deepfake) em tempo real.",
    )
    parser.add_argument("--version", action="version", version=f"voice-shield {__version__}")
    parser.add_argument("--config", help="caminho de um arquivo JSON de configuração")
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("monitor", help="monitora o microfone/loopback em tempo real")
    p.add_argument("--device", help="índice ou nome do dispositivo de entrada")
    p.add_argument(
        "--threshold", type=float, default=None, help="limiar de alerta 0-100 (padrão: 50)"
    )
    p.add_argument("--port", type=int, default=None, help="porta do dashboard local (padrão: 8765)")
    p.add_argument("--no-dashboard", action="store_true", help="não sobe o dashboard web")

    p = sub.add_parser("file", help="analisa um arquivo WAV")
    p.add_argument("path", help="caminho do arquivo WAV (16 kHz mono recomendado)")
    p.add_argument(
        "--threshold", type=float, default=None, help="limiar de alerta 0-100 (padrão: 50)"
    )
    p.add_argument("--json", action="store_true", help="imprime os resultados em JSON")

    sub.add_parser("download-model", help="baixa o modelo ONNX (primeira execução)")

    p = sub.add_parser("enroll", help="cadastra a voz de um locutor conhecido")
    p.add_argument("--name", required=True, help="nome do locutor")
    p.add_argument(
        "--files", nargs="+", required=True, help="arquivos WAV de amostra (recomendado: 3+)"
    )

    p = sub.add_parser("verify", help="compara um áudio com um locutor cadastrado")
    p.add_argument("--name", required=True, help="nome do locutor cadastrado")
    p.add_argument("path", help="arquivo WAV a comparar")

    p = sub.add_parser("speakers", help="lista ou remove locutores cadastrados")
    p.add_argument("--remove", help="remove o locutor com este nome")

    sub.add_parser("devices", help="lista os dispositivos de entrada de áudio")

    p = sub.add_parser("dashboard", help="sobe apenas o dashboard (sem captura)")
    p.add_argument("--port", type=int, default=None, help="porta do dashboard local (padrão: 8765)")
    return parser


def _load_config(args: argparse.Namespace) -> ShieldConfig:
    config = ShieldConfig()
    if getattr(args, "config", None):
        config = ShieldConfig.from_file(args.config)
    threshold = getattr(args, "threshold", None)
    if threshold is not None:
        if not 0.0 <= threshold <= 100.0:
            raise SystemExit("erro: --threshold deve estar entre 0 e 100")
        config.threshold = threshold
    return config


def _print_result(result, threshold: float) -> None:
    flag = "SUSPEITO" if result.spoof_score >= threshold else "ok"
    silence = " (silêncio)" if result.is_silence else ""
    print(
        f"janela {result.window_index:>3}  score {result.spoof_score:6.1f}/100  "
        f"{flag:<8} backend={result.backend:<10} latência={result.latency_ms:6.1f} ms{silence}"
    )


def cmd_monitor(args: argparse.Namespace, config: ShieldConfig) -> int:
    detector = SpoofDetector(config)
    backend = detector.load()
    engine = AlertEngine(config)
    state = DashboardState(engine, config)
    state.backend = backend
    server = None
    if not args.no_dashboard:
        port = args.port if args.port is not None else config.dashboard_port
        server = serve(state, port=port)
        print(f"Dashboard local: http://127.0.0.1:{port}/")
        print(f"Dock para OBS:   http://127.0.0.1:{port}/obs")
    print(f"Backend de detecção: {backend}")
    if backend == "heuristic":
        print("AVISO: modelo ONNX indisponível — usando fallback heurístico (indicativo).")
        print("Execute `voice-shield download-model` para baixar o modelo AASIST-L.")
    print(
        f"Limiar de alerta: {config.threshold:.0f} (confirmação: {config.confirm_windows} janelas)"
    )
    print("Monitorando... Pressione Ctrl+C para parar.")
    state.running = True
    device = args.device
    if device is not None:
        try:
            device = int(device)
        except ValueError:
            pass
    try:
        for window in MicrophoneSource(device=device):
            result = detector.score_window(window)
            state.current_score = result.spoof_score
            state.current_verdict = result.verdict
            state.last_latency_ms = result.latency_ms
            alert = engine.process(result)
            state.publish(
                {"kind": "result", **result.__dict__} if hasattr(result, "__dict__") else {}
            )
            _print_result(result, config.threshold)
            if alert is not None:
                print(f"\n⚠️  ALERTA: {alert.message}\n")
                state.publish({"kind": "alert", **alert.to_dict()})
    except KeyboardInterrupt:
        print("\nMonitoramento encerrado.")
    except (OSError, RuntimeError) as exc:
        print(f"\nerro: não foi possível abrir o dispositivo de áudio: {exc}", file=sys.stderr)
        print(
            "Dicas: instale o PortAudio do sistema (ex.: sudo apt install libportaudio2), "
            "liste os dispositivos com `voice-shield devices` ou analise um arquivo com "
            "`voice-shield file audio.wav`.",
            file=sys.stderr,
        )
        return 1
    finally:
        state.running = False
        if server is not None:
            server.shutdown()
    return 0


def cmd_dashboard(args: argparse.Namespace, config: ShieldConfig) -> int:
    """Sobe apenas o dashboard (sem captura), para pré-visualizar a interface."""
    engine = AlertEngine(config)
    state = DashboardState(engine, config)
    state.backend = "heuristic"
    port = args.port if args.port is not None else config.dashboard_port
    server = serve(state, port=port)
    print(f"Dashboard local: http://127.0.0.1:{port}/")
    print(f"Dock para OBS:   http://127.0.0.1:{port}/obs")
    print(
        "Modo demonstração: sem captura de áudio. Use `voice-shield monitor` para monitorar de verdade."
    )
    print("Pressione Ctrl+C para parar.")
    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        print("\nDashboard encerrado.")
    finally:
        server.shutdown()
    return 0


def cmd_file(args: argparse.Namespace, config: ShieldConfig) -> int:
    detector = SpoofDetector(config)
    backend = detector.load()
    engine = AlertEngine(config)
    samples, _rate = read_wav(args.path)
    results = detector.score_file(samples)
    if args.json:
        payload = {
            "file": str(args.path),
            "backend": backend,
            "threshold": config.threshold,
            "results": [
                {
                    "window": r.window_index,
                    "spoof_score": round(r.spoof_score, 2),
                    "verdict": r.verdict,
                    "backend": r.backend,
                    "latency_ms": round(r.latency_ms, 2),
                }
                for r in results
            ],
        }
        print(json.dumps(payload, indent=2, ensure_ascii=False))
    else:
        print(f"Arquivo: {args.path}  ({len(samples) / 16000:.1f} s, backend={backend})")
        for result in results:
            _print_result(result, config.threshold)
            engine.process(result)
        print(
            f"\nJanelas: {len(results)}  Alertas: {engine.alerts_count}  Maior score: {engine.max_score:.1f}"
        )
        if backend == "heuristic":
            print("Nota: resultados do fallback heurístico são apenas indicativos.")
    return 0


def cmd_download_model(args: argparse.Namespace, config: ShieldConfig) -> int:
    detector = SpoofDetector(config)
    path = detector.download_model()
    print(f"Modelo baixado em: {path} ({path.stat().st_size / 1024:.0f} KB)")
    print("Repositório: SpeechAntiSpoofingBenchmarks/AASIST-L (licença MIT)")
    return 0


def cmd_enroll(args: argparse.Namespace, config: ShieldConfig) -> int:
    registry = SpeakerRegistry(config.speakers_path)
    sample_sets = []
    for path in args.files:
        samples, _rate = read_wav(path)
        sample_sets.append(samples)
        print(f"amostra carregada: {path} ({len(samples) / 16000:.1f} s)")
    profile = registry.enroll(args.name, sample_sets)
    print(f"Locutor '{profile.name}' cadastrado com {profile.samples_count} amostra(s).")
    print("Os dados ficam em ~/.voice-shield/speakers.json (local).")
    return 0


def cmd_verify(args: argparse.Namespace, config: ShieldConfig) -> int:
    registry = SpeakerRegistry(config.speakers_path)
    samples, _rate = read_wav(args.path)
    try:
        outcome = registry.verify(args.name, samples, threshold=config.speaker_threshold)
    except KeyError as exc:
        print(f"erro: {exc}")
        return 1
    verdict = "COMPATÍVEL" if outcome["match"] else "DIFERENTE"
    print(
        f"Locutor '{args.name}': similaridade {outcome['similarity']:.2f} "
        f"(limiar {config.speaker_threshold:.2f}) → {verdict}"
    )
    print("Isto é um sinal de similaridade, não uma prova de identidade.")
    return 0


def cmd_speakers(args: argparse.Namespace, config: ShieldConfig) -> int:
    registry = SpeakerRegistry(config.speakers_path)
    if args.remove:
        removed = registry.remove(args.remove)
        print(
            f"Locutor '{args.remove}' removido."
            if removed
            else f"Locutor '{args.remove}' não encontrado."
        )
        return 0
    names = registry.list_names()
    if not names:
        print("Nenhum locutor cadastrado. Use: voice-shield enroll --name NOME --files a.wav b.wav")
    else:
        print("Locutores cadastrados:")
        for name in names:
            print(f"  - {name} ({registry.profiles[name].samples_count} amostra(s))")
    return 0


def cmd_devices(args: argparse.Namespace, config: ShieldConfig) -> int:
    try:
        devices = MicrophoneSource.list_devices()
    except RuntimeError as exc:
        print(f"erro: {exc}")
        return 1
    if not devices:
        print("Nenhum dispositivo de entrada encontrado.")
    for d in devices:
        print(f"  [{d['index']}] {d['name']} ({d['channels']} canal(is) de entrada)")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)
    try:
        config = _load_config(args)
    except (ValueError, FileNotFoundError) as exc:
        print(f"erro: {exc}", file=sys.stderr)
        return 2
    commands = {
        "monitor": cmd_monitor,
        "dashboard": cmd_dashboard,
        "file": cmd_file,
        "download-model": cmd_download_model,
        "enroll": cmd_enroll,
        "verify": cmd_verify,
        "speakers": cmd_speakers,
        "devices": cmd_devices,
    }
    return commands[args.command](args, config)


if __name__ == "__main__":
    raise SystemExit(main())
