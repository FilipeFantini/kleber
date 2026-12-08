# ADR 0002 — Provedor cloud via assinatura

Status: **aceito (validar login e cota na Fase 3)** · 2026-12-06 (revisado em 2026-12-08)

## Decisão

O cloud entra via **assinatura do ChatGPT, usando o provider nativo `openai-codex` do Hermes**. A ideia é aproveitar uma assinatura que já seria paga de qualquer forma, sem API paga nem créditos extras.

O cloud é a **reserva**, não o motor. O projeto existe justamente para extrair o máximo do modelo local (ADR 0003): se tudo fosse para o cloud, bastaria usar o ChatGPT direto.

## Opções descartadas

| Opção | Motivo |
|---|---|
| Claude Pro | O OAuth da Anthropic no Hermes exige Claude Max e créditos extras; o Pro não é suportado. Contornos não oficiais estão fora de questão. |
| Gemini via Antigravity | Integração não oficial. Só será reavaliada se o Codex falhar. |

## Revisão 2026-12-08: ChatGPT Go em vez do Plus

A primeira versão desta ADR usava o ChatGPT Plus e descartava o Go, já que o Plus estava disponível. No entanto, manter duas assinaturas de ~20 € (Claude e ChatGPT) não compensa, e o plano passou a ser trocar o Plus pelo **ChatGPT Go**.

Segundo a ajuda da OpenAI, o Go tem acesso ao Codex, mas um "acesso limitado". O Codex Cloud talvez não esteja incluído, o que não é um problema, porque o Hermes não depende dele: usa o backend do Codex via OAuth.

O impacto disso é uma cota bem menor, o que acaba reforçando a ADR 0003 (o cloud é exceção). A Fase 3 fica adiada para que o foco atual seja exercitar só o modelo local.

## A validar na Fase 3 (já no Go)

- Login por device code (precisa ser habilitado nas configurações de segurança do ChatGPT) e refresh do token ao longo de vários dias.
- Lista real de modelos da conta em `hermes model` e a cota de fato disponível.
- Tool calling, visão e delegação via `openai-codex`.
- Bug conhecido: `SSL: UNEXPECTED_EOF_WHILE_READING` no device login com OpenSSL 3.5+ (workaround via `OPENSSL_CONF`).

Nenhum upgrade, API paga ou crédito sem aprovação explícita.
