# Política de Segurança do Voice Shield

## Privacidade por design

- **Todo o processamento de áudio é local.** O áudio capturado pelo microfone ou pelo loopback nunca sai da máquina do usuário.
- **O único tráfego de rede do programa é o download do modelo ONNX** (766 KB, do Hugging Face), feito uma única vez na primeira execução.
- **Sem telemetria.** O Voice Shield não coleta, não envia e não vende nenhum dado — nem scores, nem embeddings, nem metadados.
- Os embeddings de locutor ficam apenas em `~/.voice-shield/speakers.json` e podem ser apagados a qualquer momento (`voice-shield speakers --remove NOME`).

## Uso responsável

O Voice Shield é uma ferramenta **defensiva**, criada para ajudar pessoas a se protegerem de golpes com voz clonada. Ao usar este projeto, você concorda em:

- **Não usar o projeto para criar, melhorar ou distribuir vozes clonadas** sem o consentimento da pessoa.
- **Não usar o projeto para enganar, fraudar ou se passar por outra pessoa.**
- **Obter consentimento** antes de cadastrar a voz de terceiros (`voice-shield enroll`).
- **Não tratar o score como prova.** Um score alto é um sinal de risco, não uma certeza. Confirme a identidade do locutor por outro canal antes de tomar qualquer decisão com consequências (transferir dinheiro, compartilhar senhas, autorizar acessos).

## Reportando uma vulnerabilidade

Se você encontrar uma vulnerabilidade de segurança, **não abra uma issue pública**. Envie um e-mail para kauecampos1505@gmail.com com o assunto `[SECURITY] Voice Shield` descrevendo:

1. O que você encontrou e onde (arquivo/linha, versão).
2. Como reproduzir.
3. O impacto que você avalia.

Você receberá uma resposta em até 7 dias. Após a correção, o problema será divulgado de forma responsável no CHANGELOG.

## O que está fora de escopo

- A precisão do modelo de detecção em si (veja "Limitações honestas" no README): um falso negativo não é uma vulnerabilidade do projeto, e sim um limite conhecido do modelo.
- Problemas em dependências de terceiros (ONNX Runtime, Hugging Face Hub): reporte ao projeto responsável, mas avise-nos se afetarem o Voice Shield.

## Versões suportadas

| Versão | Suporte |
| ------ | ------- |
| 0.1.x  | ✅ Suportada (versão atual) |
