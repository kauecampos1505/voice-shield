# Changelog

Todas as mudanças relevantes do Voice Shield são documentadas aqui.

O formato segue o [Keep a Changelog](https://keepachangelog.com/pt-BR/1.1.0/) e o projeto adota [Versionamento Semântico](https://semver.org/lang/pt-BR/).

## [Não lançado]

- Nada ainda.

## [0.1.0] — 2026-12-07

### Adicionado

- Detecção de voz sintética/clonada com o modelo **AASIST-L** (ONNX, 766 KB, licença MIT), baixado do Hugging Face na primeira execução, rodando localmente na CPU.
- Fallback heurístico (energia + planura espectral + cruzamento por zero), sempre identificado como `backend="heuristic"` e `confidence="low"`.
- CLI completa: `monitor`, `file`, `download-model`, `enroll`, `verify`, `speakers`, `devices`, `dashboard`.
- Motor de alertas com confirmação por janelas consecutivas e cooldown, com log local em `events.jsonl`.
- Verificação de locutor: cadastro local de voz (embedding espectral + similaridade cosseno) e comparação.
- Dashboard web local (biblioteca padrão, sem dependências externas): score em tempo real, gráfico, histórico de eventos, ajuste de limiar e API (`/api/status`, `/api/events` SSE, `/api/config`).
- Dock para OBS (`/obs`): página leve para *browser source*, com alerta visual.
- Logotipo profissional (`assets/logo.png` 1024×1024 e `assets/logo.svg`).
- 44 testes automatizados (pytest) + lint com Ruff.
- Documentação: README em pt-BR e em inglês, CONTRIBUTING, Código de Conduta, SECURITY, CHANGELOG e ficha do modelo em `docs/`.
- CI no GitHub Actions (Python 3.10–3.13): Ruff + pytest.
