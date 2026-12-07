<p align="center">
  <img src="assets/logo.png" alt="Voice Shield" width="128">
</p>

<h1 align="center">Voice Shield 🛡️</h1>

<p align="center">
  <strong>Detector open-source de voz clonada (deepfake) em tempo real para chamadas e lives — 100% local.</strong>
</p>

<p align="center">
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-blue.svg" alt="Licença MIT"></a>
  <a href="https://github.com/kauecampos1505/voice-shield/actions/workflows/ci.yml"><img src="https://github.com/kauecampos1505/voice-shield/actions/workflows/ci.yml/badge.svg" alt="Status do CI"></a>
  <img src="https://img.shields.io/badge/python-3.10%2B-blue.svg" alt="Python 3.10+">
  <img src="https://img.shields.io/badge/version-0.1.0-blue.svg" alt="Versão 0.1.0">
</p>

Com 3 segundos de amostra, hoje é possível clonar a voz de qualquer pessoa. Golpes com voz clonada explodiram — a Pindrop registrou alta de mais de 1.300% em fraudes de voz deepfake — e atingem call centers, empresas, criadores e famílias. As ferramentas de detecção existentes são enterprise, fechadas e caras (Reality Defender: US$ 399/mês; Resemble AI Detect: US$ 350/mês). O Voice Shield é a alternativa aberta e gratuita: ele ouve o áudio da chamada, analisa cada janela de ~4 segundos com um modelo de anti-spoofing e mostra um score de 0 a 100 com alerta na tela — sem que nenhum áudio saia da sua máquina.

> **English summary:** Voice Shield is a free, open-source, real-time cloned-voice (deepfake) detector for calls and livestreams. It analyzes system audio locally on CPU with an AASIST-L ONNX model, shows a live 0–100 spoof score on a local web dashboard and an OBS dock, and never sends audio anywhere. See [README.en.md](README.en.md) for the full English version.

---

## Status

| Item | Estado |
| --- | --- |
| Detecção por arquivo WAV | ✅ Implementado e testado |
| Modelo ONNX AASIST-L (download na 1ª execução) | ✅ Implementado e verificado |
| Fallback heurístico (sem modelo) | ✅ Implementado e testado |
| Motor de alertas (confirmação + cooldown) | ✅ Implementado e testado |
| Verificação de locutor (enrollment) | ✅ Implementado e testado |
| Dashboard web local + dock OBS | ✅ Implementado e testado |
| Monitoramento por microfone/loopback | ✅ Implementado (requer PortAudio; veja "Capturando o áudio da chamada") |
| Integração com Zoom/Meet/Discord | 🔜 Roadmap — via dispositivo de loopback do sistema |
| Modelo treinado para português | 🔜 Roadmap — o modelo atual é multilíngue, não específico para pt-BR |
| App mobile / instalador com 1 clique | 🔜 Roadmap |

**Versão atual: 0.1.0** — software em estágio inicial (alpha). Funciona, mas trate os resultados como um sinal de risco, não como prova.

---

## Como funciona

```
Microfone / loopback ──► janelas de ~4 s @16 kHz ──► AASIST-L (ONNX, CPU)
                                                              │
                                                    score de spoof 0–100
                                                              │
                                              ┌───────────────┴───────────────┐
                                              ▼                               ▼
                                    Motor de alertas                 Dashboard local
                              (2 janelas + cooldown)              (score, gráfico,
                                                                   histórico, OBS)
```

1. **Captura** — o áudio do microfone ou do loopback do sistema é dividido em janelas de 64.600 amostras (~4,04 s) a 16 kHz.
2. **Detecção** — cada janela passa pelo modelo **AASIST-L** (ONNX, 766 KB, licença MIT), baixado uma única vez do Hugging Face na primeira execução. A saída são 2 logits (índice 1 = voz real); o score é a probabilidade softmax da classe *spoof*, em 0–100.
3. **Alerta** — um alerta só é emitido após **2 janelas consecutivas** acima do limiar (padrão: 50), com pausa de 30 s entre alertas. Isso evita falsos positivos de um pico isolado.
4. **Visualização** — o dashboard local mostra o score em tempo real, o gráfico, o histórico de eventos e permite ajustar o limiar. O dock para OBS (`/obs`) mostra o status em uma página leve para usar como *browser source* na live.

Sem o modelo, o Voice Shield usa um **fallback heurístico** (energia + planura espectral + cruzamento por zero), sempre marcado como `backend="heuristic"` e `confidence="low"` — é apenas um indicativo.

### Verificação de locutor

Além da detecção de spoofing, é possível cadastrar a voz de uma pessoa conhecida (`enroll`) e comparar um trecho com ela (`verify`). O comparador usa um embedding espectral local (log-mel + pitch) e similaridade cosseno. É um sinal adicional — **não é prova de identidade** e não substitui a confirmação por outro canal.

---

## Instalação

**Requisitos:** Python 3.10+ e, para captura ao vivo, o PortAudio do sistema.

```bash
# Linux (Debian/Ubuntu) — PortAudio para captura de microfone
sudo apt install libportaudio2

# macOS
brew install portaudio

# Windows: o instalador do Python já inclui o necessário na maioria dos casos.
# Se houver erro de PortAudio, instale-o pelo gerenciador de pacotes do sistema.
```

```bash
git clone https://github.com/kauecampos1505/voice-shield.git
cd voice-shield
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -e .
pip install -e ".[microphone,model-download]"   # captura + download do modelo
```

Na primeira execução, o modelo ONNX (766 KB) é baixado do Hugging Face para `~/.voice-shield/models/`. Para baixar antecipadamente:

```bash
voice-shield download-model
```

## Quickstart

```bash
# 1. Analisar um arquivo WAV (sem microfone — o jeito mais rápido de testar)
python examples/generate_test_audio.py
voice-shield file examples/tone_440hz.wav

# 2. Monitorar o microfone em tempo real (abre o dashboard em http://127.0.0.1:8765/)
voice-shield monitor

# 3. Ver só o dashboard, sem capturar áudio
voice-shield dashboard

# 4. Listar dispositivos de entrada e monitorar um específico
voice-shield devices
voice-shield monitor --device 1 --threshold 60
```

Saída de exemplo do comando `file` (tom senoidal de teste — não é voz humana, por isso o score é alto; veja "Limitações"):

```
Arquivo: examples/tone_440hz.wav  (8.0 s, backend=onnx)
janela   0  score  100.0/100  SUSPEITO backend=onnx       latência= 420.6 ms
janela   1  score  100.0/100  SUSPEITO backend=onnx       latência= 492.1 ms

Janelas: 2  Alertas: 1  Maior score: 100.0
```

## Capturando o áudio da chamada

O Voice Shield analisa o que o microfone capta. Para analisar **a voz de quem está falando com você** (Zoom, Meet, Discord), é preciso rotear o áudio da chamada para uma entrada que o programa consiga ler:

| Sistema | Como fazer |
| --- | --- |
| **Linux (PipeWire/PulseAudio)** | Use o monitor do dispositivo de saída como fonte (ex.: `pactl load-module module-loopback` ou selecione o monitor no `pavucontrol`) e passe o dispositivo com `--device`. |
| **Windows** | Ative o "Stereo Mix" (Mixagem Estéreo) nas configurações de som, ou use um cabo de áudio virtual (ex.: VB-Audio Virtual Cable). |
| **macOS** | Use um dispositivo virtual (ex.: BlackHole) e configure a saída da chamada para ele. |

O modo mais simples e confiável para começar é o microfone: coloque o alto-falante da chamada próximo ao microfone, ou use fones com microfone embutido.

## Verificação de locutor

```bash
# Cadastre 3 ou mais amostras da voz da pessoa (WAV, 2 s ou mais cada)
voice-shield enroll --name "Maria" --files maria1.wav maria2.wav maria3.wav

# Compare um trecho com a voz cadastrada
voice-shield verify --name "Maria" trecho-da-ligacao.wav
# Saída: Locutor 'Maria': similaridade 0.93 (limiar 0.75) → COMPATÍVEL

# Listar e remover
voice-shield speakers
voice-shield speakers --remove "Maria"
```

> O cadastro de voz de terceiros exige o consentimento da pessoa. Os embeddings ficam apenas em `~/.voice-shield/speakers.json` e podem ser apagados a qualquer momento.

## Dashboard e OBS

Com o monitoramento rodando, abra:

- **Dashboard:** http://127.0.0.1:8765/ — score em tempo real, gráfico, histórico de eventos e ajuste do limiar.
- **Dock OBS:** http://127.0.0.1:8765/obs — página leve para usar como *browser source* no OBS (largura sugerida: 640 px). Fica verde durante o monitoramento e pisca em vermelho com o texto "VOZ SUSPEITA" quando há alerta.

A API local também está disponível: `GET /api/status`, `GET /api/events` (Server-Sent Events) e `POST /api/config` (ajuste do limiar). O servidor escuta apenas em `127.0.0.1` por padrão.

## Configuração

Variáveis de ambiente (prefixo `VOICE_SHIELD_`) ou arquivo JSON (`--config config.json`):

| Opção | Padrão | Descrição |
| --- | --- | --- |
| `VOICE_SHIELD_THRESHOLD` | `50` | Limiar de alerta (0–100) |
| `VOICE_SHIELD_CONFIRM_WINDOWS` | `2` | Janelas consecutivas acima do limiar para alertar |
| `VOICE_SHIELD_COOLDOWN` | `30` | Segundos de pausa entre alertas |
| `VOICE_SHIELD_SPEAKER_THRESHOLD` | `0.75` | Similaridade mínima (0–1) para verificação de locutor |

---

## Limitações honestas

- **Isto é uma ferramenta de alerta, não uma garantia.** Um score alto é um sinal de risco: confirme a identidade do locutor por outro canal (ligue de volta, peça uma informação que só a pessoa saberia, use outro meio de contato) antes de agir.
- **A precisão depende do modelo.** O AASIST-L foi avaliado pelos mantenedores com EER de 0,83% no ASVspoof2019 LA (em domínio), mas 12–17% no ASVspoof2021 e mais de 40% no conjunto InTheWild (fora do domínio) — ou seja, em áudio do mundo real, com ruído, compressão de chamada e geradores novos, a taxa de erro é bem maior. Não inventamos benchmarks próprios: esses números são do model card do AASIST-L.
- **Geradores novos evoluem.** Um detector treinado em vozes sintéticas de 2024 pode não reconhecer um gerador de 2026. O projeto precisa de atualização contínua de modelos.
- **O modelo não é específico para português.** Ele é multilíngue e generalista; o desempenho em pt-BR não foi medido por nós.
- **Tons sintéticos e ruído não são voz.** Áudios de teste gerados por computador (tons puros, ruído branco) podem receber scores altos — isso não significa que o detector "errou": ele foi treinado para distinguir voz humana real de outra coisa.
- **O fallback heurístico é apenas um indicativo.** Sem o modelo ONNX, os scores não têm a mesma confiabilidade e nunca devem ser usados para decisões.
- **A verificação de locutor não é biometria forense.** Similaridade alta não prova identidade; similaridade baixa não prova fraude.

---

## Arquitetura

```mermaid
flowchart LR
    A[Microfone / loopback] --> B[AudioSource\njanelas de 4,04 s]
    B --> C[SpoofDetector\nAASIST-L ONNX]
    C --> D[AlertEngine\nconfirmação + cooldown]
    D --> E[Dashboard local\nHTTP + SSE]
    D --> F[events.jsonl\nlog local]
    C -.-> G[Fallback heurístico\nsem modelo]
    H[SpeakerRegistry] -.-> I[Verificação de locutor]
```

Detalhes em [docs/architecture.md](docs/architecture.md) e [docs/model.md](docs/model.md).

## Estrutura do repositório

```
voice-shield/
├── assets/                  # logo.png (1024×1024) e logo.svg
├── docs/                    # arquitetura e ficha do modelo
├── examples/                # gerador de áudios de teste + WAVs de exemplo
├── src/voice_shield/
│   ├── __init__.py          # versão e metadados
│   ├── __main__.py          # python -m voice_shield
│   ├── audio.py             # captura, janelas, leitura/escrita de WAV
│   ├── alerts.py            # motor de alertas (confirmação + cooldown)
│   ├── cli.py               # interface de linha de comando
│   ├── config.py            # configuração (env vars / JSON)
│   ├── dashboard.py         # servidor web local (stdlib) + SSE
│   ├── detection.py         # AASIST-L ONNX + fallback heurístico
│   ├── speaker.py           # enrollment e verificação de locutor
│   └── static/              # dashboard.html e obs_dock.html
├── tests/                   # pytest (44 testes)
├── .github/workflows/ci.yml # CI: Python 3.10–3.13, ruff + pytest
├── CHANGELOG.md
├── CODE_OF_CONDUCT.md
├── CONTRIBUTING.md
├── LICENSE                  # MIT
├── README.en.md
├── README.md
└── SECURITY.md
```

## Testes

```bash
pip install -e ".[dev]"
python -m pytest tests/ -v
python -m ruff check src tests
python -m ruff format --check src tests
```

São 44 testes cobrindo janelamento de áudio, leitura/escrita de WAV, detector (ONNX e fallback), verificação de locutor, motor de alertas e as rotas do dashboard. O teste do backend ONNX baixa o modelo (766 KB) na primeira execução e pula se não houver rede.

## Contribuindo

Contribuições são bem-vindas — veja [CONTRIBUTING.md](CONTRIBUTING.md) e o [Código de Conduta](CODE_OF_CONDUCT.md). Por favor, não envie áudios reais de terceiros em issues ou pull requests.

## Segurança e privacidade

- **Todo o processamento é local.** O áudio capturado nunca sai da máquina. O único tráfego de rede é o download do modelo (uma vez) e nada mais.
- **Sem telemetria.** O Voice Shield não coleta, não envia e não vende nenhum dado.
- Veja [SECURITY.md](SECURITY.md) para reportar vulnerabilidades e para as regras de uso responsável.

## Agradecimentos e créditos

- Modelo **AASIST-L** — [SpeechAntiSpoofingBenchmarks/AASIST-L](https://huggingface.co/SpeechAntiSpoofingBenchmarks/AASIST-L) (licença MIT), baseado em [AASIST](https://github.com/clovaai/aasist) (Jung et al., ICASSP 2022) e no trabalho de avaliação da comunidade SpeechAntiSpoofingBenchmarks.
- Arquitetura AASIST: Jung et al., "AASIST: Audio Anti-Spoofing using Integrated Spectro-Temporal Graph Attention Networks", ICASSP 2022 — https://arxiv.org/abs/2110.01200

## Licença

MIT — veja [LICENSE](LICENSE). Copyright (c) 2026 Kauê Cerqueira Martins Campos.
