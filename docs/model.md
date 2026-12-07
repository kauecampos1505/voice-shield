# Ficha do modelo — AASIST-L (detecção padrão do Voice Shield)

## Identificação

| Campo | Valor |
| --- | --- |
| Modelo | AASIST-L |
| Repositório | [SpeechAntiSpoofingBenchmarks/AASIST-L](https://huggingface.co/SpeechAntiSpoofingBenchmarks/AASIST-L) |
| Arquivo | `aasist-l.onnx` — 766 KB |
| Formato | ONNX (opset compatível com ONNX Runtime CPU) |
| Licença | MIT (herdada de [clovaai/aasist](https://github.com/clovaai/aasist)) |
| Arquitetura | AASIST — *Audio Anti-Spoofing using Integrated Spectro-Temporal Graph Attention Networks* (Jung et al., ICASSP 2022) |
| Parâmetros | ~0,3 M (variante leve do AASIST) |
| Entrada | Onda bruta, mono, 16 kHz, exatamente 64.600 amostras (~4,04 s) |
| Saída | 2 logits; índice 1 = *bona fide* (voz real) |
| Paper | https://arxiv.org/abs/2110.01200 |

## Como o Voice Shield usa o modelo

1. A janela de áudio (64.600 amostras float32 @16 kHz) é enviada ao ONNX Runtime (CPU).
2. Os logits passam por softmax; o score de spoof é `P(classe 0) × 100`.
3. O limiar padrão de alerta é 50, com confirmação de 2 janelas consecutivas (ajustável).

## Desempenho reportado pelos mantenedores

Números do model card do AASIST-L (EER — *equal error rate*; menor é melhor). **Não medimos estes números nós mesmos**; eles são reproduzidos aqui para transparência.

| Conjunto de avaliação | EER |
| --- | --- |
| ASVspoof2019 LA (em domínio) | 0,83% |
| ASVspoof2021 LA | 12,35% |
| ASVspoof2021 DF | 17,04% |
| InTheWild | 43,01% |
| CD-ADD | 51,05% |

Leitura honesta: o modelo é forte no conjunto em que foi treinado e bem mais fraco em áudio do mundo real (InTheWild) e em geradores novos (CD-ADD). É por isso que o Voice Shield se apresenta como ferramenta de alerta, não como garantia.

## Por que este modelo (e não outro)

| Candidato | Tamanho | Licença | Motivo da escolha / rejeição |
| --- | --- | --- | --- |
| **AASIST-L (escolhido)** | 766 KB | MIT | Pequeno, CPU, licença permissiva, ONNX pronto. |
| SpeechAntiSpoofingBenchmarks/AASIST | ~1,2 MB (pth) | MIT | Requer PyTorch e o código `_net.py`; sem ONNX oficial leve. |
| lab260/Spectra-AASIST3 | 1,28 GB | Apache-2.0 | XLS-R 300M + AASIST; pesado demais para download na 1ª execução. |
| Limitless-8/spectra-aasist3-int8 | 364 MB | (derivativo acadêmico) | INT8, menor, mas ainda 400× maior que o AASIST-L e de origem não oficial. |
| Hashim-Bhagad/voiceguard-xlsr-aasist-indic | 1,26 GB | CC-BY-NC-4.0 | **Não comercial** — incompatível com uso por empresas. |

## Limitações do modelo

- Treinado majoritariamente em inglês e em conjuntos de *spoofing* de 2019–2021; o desempenho em pt-BR não foi medido.
- Não distingue "voz sintética" de "voz processada" (ex.: compressão agressiva de chamada, ruído, eco) — esses artefatos podem elevar o score.
- Tons puros, música e ruído não são voz humana e tendem a receber scores altos.
- Geradores lançados depois do treino podem não ser detectados.

## Atualizando o modelo

Para trocar o modelo padrão, ajuste `model_repo`, `model_file` e `model_url` em `ShieldConfig` (ou no arquivo de configuração JSON) e documente a troca aqui: inclua repositório, licença, tamanho, entrada/saída e os números de avaliação com fonte. Modelos com licença não comercial (ex.: CC-BY-NC) **não** podem ser o padrão do projeto, pois impediriam o uso por empresas.
