# Contribuindo com o Voice Shield

Obrigado por querer contribuir! Este guia vale para qualquer pessoa — de um primeiro pull request a uma integração nova.

## Como contribuir

1. Faça um fork do repositório e crie uma branch a partir de `main`:
   `git checkout -b feat/minha-melhoria` ou `fix/corrige-bug`.
2. Instale as dependências de desenvolvimento:
   ```bash
   pip install -e ".[dev]"
   ```
3. Faça suas mudanças com testes. Rode antes de abrir o PR:
   ```bash
   python -m pytest tests/ -q
   python -m ruff check src tests
   python -m ruff format src tests
   ```
4. Abra o pull request com uma descrição clara do que mudou e por quê. Se for uma correção de bug, inclua como reproduzir o problema.

## Padrões do projeto

- **Python 3.10+**, tipagem com `from __future__ import annotations`.
- **Testes para todo comportamento novo.** O CI roda `pytest` e falha sem eles.
- **Nunca afirme precisão que não foi medida.** Não inclua números de benchmark, EER ou acurácia sem citar a fonte e a metodologia. O README tem uma seção de limitações honestas — mantenha-a atualizada se o comportamento mudar.
- **Privacidade em primeiro lugar.** Nada no projeto pode enviar áudio, embeddings ou qualquer dado do usuário para a rede. O único tráfego permitido é o download do modelo (uma vez).
- **Sem segredos.** Nunca commite chaves, tokens, credenciais ou áudios reais de terceiros.
- **Documentação em pt-BR primeiro**, com resumo em inglês quando a mudança for visível ao usuário.

## Áreas que mais precisam de ajuda

- Suporte a novos modelos de detecção (com ficha de modelo documentada em `docs/model.md`).
- Captura de loopback no Windows e no macOS com instruções testadas.
- Avaliação do modelo em português (pt-BR) com metodologia aberta e reprodutível.
- Traduções do README e do dashboard.
- Melhorias de acessibilidade do dashboard.

## Código de conduta

Ao participar, você concorda com o [Código de Conduta](CODE_OF_CONDUCT.md). Seja respeitoso e direto.
