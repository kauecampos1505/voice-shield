# Arquitetura do Voice Shield

## Visão geral

O Voice Shield é uma aplicação Python de linha de comando com um dashboard web local. Todo o processamento acontece na máquina do usuário; não há backend em nuvem.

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

## Módulos

| Módulo | Responsabilidade |
| --- | --- |
| `config.py` | Configuração central (padrões, variáveis de ambiente `VOICE_SHIELD_*`, arquivo JSON, caminhos de dados). |
| `audio.py` | Captura (`MicrophoneSource`, via `sounddevice`, opcional), janelamento (`iter_windows`), leitura/escrita de WAV (biblioteca padrão) e reamostragem linear. |
| `detection.py` | `SpoofDetector`: backend ONNX (AASIST-L) com download na primeira execução e fallback heurístico identificado. |
| `speaker.py` | `SpeakerRegistry`: embedding espectral (log-mel + pitch), similaridade cosseno, persistência local em JSON. |
| `alerts.py` | `AlertEngine`: confirmação por janelas consecutivas, cooldown, histórico em memória e log `events.jsonl`. |
| `dashboard.py` | Servidor HTTP local (biblioteca padrão, `ThreadingHTTPServer`): páginas, API JSON e Server-Sent Events. |
| `cli.py` | Subcomandos: `monitor`, `file`, `download-model`, `enroll`, `verify`, `speakers`, `devices`, `dashboard`. |

## Fluxo de uma janela de áudio

1. `MicrophoneSource` (ou `read_wav`) produz amostras float32 mono @16 kHz.
2. `iter_windows` corta o fluxo em janelas de 64.600 amostras (~4,04 s). A última janela incompleta é preenchida com zeros.
3. `SpoofDetector.score_window` calcula o score:
   - **ONNX:** logits do AASIST-L → softmax → probabilidade da classe *spoof* × 100. Latência típica medida: ~400–500 ms por janela em CPU (VM de testes).
   - **Heurístico:** planura espectral + cruzamento por zero + concentração de energia → score 0–100, marcado como indicativo.
   - Janelas de silêncio (RMS < −50 dBFS) recebem score 0 e não contam para confirmação.
4. `AlertEngine.process` atualiza a contagem de janelas consecutivas acima do limiar e emite o alerta (com cooldown), registrando o evento.
5. O `DashboardState` publica o evento para os assinantes SSE e o dashboard atualiza score, gráfico e histórico.

## Decisões de design

- **Biblioteca padrão para o servidor web.** O dashboard usa apenas `http.server`, sem Flask/FastAPI, para manter a instalação leve e reduzir a superfície de dependências. O servidor escuta só em `127.0.0.1`.
- **Modelo pequeno e de licença permissiva.** O AASIST-L (ONNX, 766 KB, MIT) foi escolhido porque cabe no download da primeira execução, roda em CPU e tem licença compatível com o projeto. Modelos maiores (ex.: XLS-R + AASIST, ~1,3 GB) foram descartados para a v0.1.0 — ver `docs/model.md`.
- **Fallback sempre identificado.** Quando o modelo não está disponível, o sistema continua funcionando com a heurística, mas cada resultado carrega `backend="heuristic"` e `confidence="low"`. Nada é apresentado como saída do modelo quando não é.
- **Sem dependências pesadas no núcleo.** `numpy` e `onnxruntime` são as únicas dependências obrigatórias. `sounddevice` (microfone) e `huggingface_hub` (download) são opcionais.
- **Dados locais.** Eventos (`events.jsonl`), embeddings (`speakers.json`) e o modelo ficam em `~/.voice-shield/`, fora do repositório.

## Limites conhecidos

- A latência por janela (~0,4–0,5 s em CPU) é menor que a duração da janela (4,04 s), então o pipeline acompanha o tempo real — mas não há paralelismo entre janelas.
- O dashboard mantém no máximo 500 eventos em memória; o log em disco (`events.jsonl`) cresce sem rotação na v0.1.0.
- Não há autenticação no dashboard: ele só escuta em `127.0.0.1` e não deve ser exposto na rede.
