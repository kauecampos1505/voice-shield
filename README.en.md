<p align="center">
  <img src="assets/logo.png" alt="Voice Shield" width="128">
</p>

<h1 align="center">Voice Shield 🛡️</h1>

<p align="center">
  <strong>Free, open-source, real-time cloned-voice (deepfake) detector for calls and livestreams — 100% local.</strong>
</p>

<p align="center">
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-blue.svg" alt="MIT License"></a>
  <a href="https://github.com/kauecampos1505/voice-shield/actions/workflows/ci.yml"><img src="https://github.com/kauecampos1505/voice-shield/actions/workflows/ci.yml/badge.svg" alt="CI status"></a>
  <img src="https://img.shields.io/badge/python-3.10%2B-blue.svg" alt="Python 3.10+">
  <img src="https://img.shields.io/badge/version-0.1.0-blue.svg" alt="Version 0.1.0">
</p>

With 3 seconds of audio, anyone's voice can be cloned today. Cloned-voice scams have exploded — Pindrop recorded a rise of over 1,300% in voice-deepfake fraud — hitting call centers, companies, creators and families. Existing detection tools are enterprise, closed and expensive (Reality Defender: $399/month; Resemble AI Detect: $350/month). Voice Shield is the free, open alternative: it listens to call audio, analyzes each ~4-second window with an anti-spoofing model, and shows a 0–100 score with an on-screen alert — without any audio ever leaving your machine.

> **Versão em português:** see [README.md](README.md) for the full Portuguese documentation.

---

## Status

| Item | State |
| --- | --- |
| File analysis (WAV) | ✅ Implemented and tested |
| AASIST-L ONNX model (downloaded on first run) | ✅ Implemented and verified |
| Heuristic fallback (no model) | ✅ Implemented and tested |
| Alert engine (confirmation + cooldown) | ✅ Implemented and tested |
| Speaker verification (enrollment) | ✅ Implemented and tested |
| Local web dashboard + OBS dock | ✅ Implemented and tested |
| Microphone/loopback monitoring | ✅ Implemented (requires PortAudio; see "Capturing call audio") |
| Zoom/Meet/Discord integration | 🔜 Roadmap — via system loopback device |
| Model trained for Portuguese | 🔜 Roadmap — the current model is multilingual, not pt-BR-specific |
| Mobile app / one-click installer | 🔜 Roadmap |

**Current version: 0.1.0** — early-stage software (alpha). It works, but treat results as a risk signal, not proof.

---

## How it works

```
Microphone / loopback ──► ~4 s windows @16 kHz ──► AASIST-L (ONNX, CPU)
                                                              │
                                                    spoof score 0–100
                                                              │
                                              ┌───────────────┴───────────────┐
                                              ▼                               ▼
                                    Alert engine                    Local dashboard
                              (2 windows + cooldown)              (score, chart,
                                                                   history, OBS)
```

1. **Capture** — microphone or system loopback audio is split into 64,600-sample (~4.04 s) windows at 16 kHz.
2. **Detection** — each window goes through the **AASIST-L** model (ONNX, 766 KB, MIT license), downloaded once from Hugging Face on first run. Output is 2 logits (index 1 = bona fide); the score is the softmax probability of the *spoof* class, 0–100.
3. **Alerting** — an alert is only raised after **2 consecutive windows** above the threshold (default: 50), with a 30 s cooldown between alerts, to avoid false positives from a single spike.
4. **Visualization** — the local dashboard shows the live score, a chart, event history and threshold settings. The OBS dock (`/obs`) is a lightweight page for use as a browser source in your stream.

Without the model, Voice Shield uses a **heuristic fallback** (energy + spectral flatness + zero-crossing rate), always labeled `backend="heuristic"` and `confidence="low"` — indicative only.

### Speaker verification

You can also enroll a known person's voice (`enroll`) and compare a clip against it (`verify`). The comparison uses a local spectral embedding (log-mel + pitch) and cosine similarity. It is an additional signal — **not proof of identity** — and never replaces confirming through another channel.

---

## Installation

**Requirements:** Python 3.10+ and, for live capture, the system PortAudio library.

```bash
# Linux (Debian/Ubuntu) — PortAudio for microphone capture
sudo apt install libportaudio2

# macOS
brew install portaudio
```

```bash
git clone https://github.com/kauecampos1505/voice-shield.git
cd voice-shield
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -e .
pip install -e ".[microphone,model-download]"   # capture + model download
```

On first run, the ONNX model (766 KB) is downloaded from Hugging Face to `~/.voice-shield/models/`. To download it upfront:

```bash
voice-shield download-model
```

## Quickstart

```bash
# 1. Analyze a WAV file (no microphone — the fastest way to test)
python examples/generate_test_audio.py
voice-shield file examples/tone_440hz.wav

# 2. Monitor the microphone in real time (dashboard at http://127.0.0.1:8765/)
voice-shield monitor

# 3. Dashboard only, no audio capture
voice-shield dashboard

# 4. List input devices and monitor a specific one
voice-shield devices
voice-shield monitor --device 1 --threshold 60
```

## Capturing call audio

Voice Shield analyzes what the microphone captures. To analyze **the other person's voice** (Zoom, Meet, Discord), route the call audio to an input the program can read:

| System | How |
| --- | --- |
| **Linux (PipeWire/PulseAudio)** | Use the output-device monitor as a source (e.g. `pactl load-module module-loopback`, or pick the monitor in `pavucontrol`) and pass the device with `--device`. |
| **Windows** | Enable "Stereo Mix" in sound settings, or use a virtual audio cable (e.g. VB-Audio Virtual Cable). |
| **macOS** | Use a virtual device (e.g. BlackHole) and set the call output to it. |

The simplest reliable way to start is the microphone: place the call speaker near the microphone, or use headphones with a built-in mic.

## Speaker verification

```bash
voice-shield enroll --name "Maria" --files maria1.wav maria2.wav maria3.wav
voice-shield verify --name "Maria" call-clip.wav
voice-shield speakers
voice-shield speakers --remove "Maria"
```

> Enrolling someone else's voice requires their consent. Embeddings live only in `~/.voice-shield/speakers.json` and can be deleted at any time.

## Dashboard and OBS

While monitoring, open:

- **Dashboard:** http://127.0.0.1:8765/ — live score, chart, event history, threshold settings.
- **OBS dock:** http://127.0.0.1:8765/obs — lightweight page for use as an OBS browser source (suggested width: 640 px). It stays green while monitoring and flashes red with "SUSPECT VOICE" on alert.

Local API: `GET /api/status`, `GET /api/events` (Server-Sent Events), `POST /api/config` (threshold). The server binds to `127.0.0.1` only by default.

## Configuration

Environment variables (`VOICE_SHIELD_` prefix) or a JSON file (`--config config.json`):

| Option | Default | Description |
| --- | --- | --- |
| `VOICE_SHIELD_THRESHOLD` | `50` | Alert threshold (0–100) |
| `VOICE_SHIELD_CONFIRM_WINDOWS` | `2` | Consecutive windows above threshold to alert |
| `VOICE_SHIELD_COOLDOWN` | `30` | Seconds between alerts |
| `VOICE_SHIELD_SPEAKER_THRESHOLD` | `0.75` | Minimum similarity (0–1) for speaker verification |

---

## Honest limitations

- **This is an alerting tool, not a guarantee.** A high score is a risk signal: confirm the speaker's identity through another channel before acting.
- **Accuracy depends on the model.** The maintainers report an EER of 0.83% on ASVspoof2019 LA (in-domain), but 12–17% on ASVspoof2021 and over 40% on the InTheWild set (out-of-domain) — real-world audio with noise, call compression and new generators has a much higher error rate. We did not invent our own benchmarks; these numbers come from the AASIST-L model card.
- **New generators keep evolving.** A detector trained on 2024 synthetic voices may not recognize a 2026 generator. The project needs continuous model updates.
- **The model is not Portuguese-specific.** It is multilingual and general-purpose; performance in pt-BR has not been measured by us.
- **Synthetic tones and noise are not speech.** Computer-generated test audio (pure tones, white noise) can score high — that does not mean the detector "failed": it was trained to tell real human speech from everything else.
- **The heuristic fallback is indicative only.** Without the ONNX model, scores are not as reliable and must never drive decisions.
- **Speaker verification is not forensic biometrics.** High similarity does not prove identity; low similarity does not prove fraud.

---

## Architecture

```mermaid
flowchart LR
    A[Microphone / loopback] --> B[AudioSource\n4.04 s windows]
    B --> C[SpoofDetector\nAASIST-L ONNX]
    C --> D[AlertEngine\nconfirmation + cooldown]
    D --> E[Local dashboard\nHTTP + SSE]
    D --> F[events.jsonl\nlocal log]
    C -.-> G[Heuristic fallback\nno model]
    H[SpeakerRegistry] -.-> I[Speaker verification]
```

See [docs/architecture.md](docs/architecture.md) and [docs/model.md](docs/model.md) for details.

## Tests

```bash
pip install -e ".[dev]"
python -m pytest tests/ -v
python -m ruff check src tests
python -m ruff format --check src tests
```

44 tests cover audio windowing, WAV read/write, the detector (ONNX and fallback), speaker verification, the alert engine and the dashboard routes. The ONNX backend test downloads the model (766 KB) on first run and skips if there is no network.

## Contributing

Contributions are welcome — see [CONTRIBUTING.md](CONTRIBUTING.md) and the [Code of Conduct](CODE_OF_CONDUCT.md). Please do not submit real audio of third parties in issues or pull requests.

## Security and privacy

- **All processing is local.** Captured audio never leaves the machine. The only network traffic is the one-time model download.
- **No telemetry.** Voice Shield does not collect, send or sell any data.
- See [SECURITY.md](SECURITY.md) to report vulnerabilities and for responsible-use rules.

## Credits

- **AASIST-L** model — [SpeechAntiSpoofingBenchmarks/AASIST-L](https://huggingface.co/SpeechAntiSpoofingBenchmarks/AASIST-L) (MIT license), based on [AASIST](https://github.com/clovaai/aasist) (Jung et al., ICASSP 2022).
- AASIST architecture: Jung et al., "AASIST: Audio Anti-Spoofing using Integrated Spectro-Temporal Graph Attention Networks", ICASSP 2022 — https://arxiv.org/abs/2110.01200

## License

MIT — see [LICENSE](LICENSE). Copyright (c) 2026 Kauê Cerqueira Martins Campos.
