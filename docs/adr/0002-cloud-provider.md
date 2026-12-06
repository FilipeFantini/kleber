# ADR 0002 — Provedor cloud via assinatura

Status: **proposto — depende de validação na Fase 3** · 2026-12-06

## O que a pesquisa já eliminou ou confirmou

| Opção | Situação |
|---|---|
| ChatGPT Go/Plus via `openai-codex` (OAuth nativo do Hermes) | **Candidato principal.** Login por device code (`hermes auth add openai-codex`), funciona headless/VPS. Precisa habilitar "device code login" nas configurações de segurança do ChatGPT. Credenciais em `HERMES_HOME/auth.json`. |
| Claude Pro | **Inviável.** OAuth Anthropic no Hermes exige Claude Max + créditos extras; Pro não é suportado. Plugins de terceiros que contornem isso estão fora (regra de não burlar restrições). |
| Gemini via Antigravity | Não priorizado: integração não oficial no Hermes; só reavaliar se Codex falhar. |

## Pontos a validar (Fase 3)

- **Cota compartilhada:** Codex local (CLI/IDE/T3 Code) e Hermes consomem a mesma janela de 5 h + limite semanal da conta. Se o Codex do T3 usa a mesma conta, o assistente compete com o uso de código.
- **Modelos disponíveis no Go:** fontes indicam que Free/Go só recebem o modelo intermediário (Terra), Plus+ recebem os maiores. Conferir a lista real em `hermes model` com a conta.
- Refresh de token por dias seguidos, tool calling, visão e delegação usando o provider `openai-codex`.
- Bug conhecido: `SSL: UNEXPECTED_EOF_WHILE_READING` no device login com OpenSSL 3.5+ (workaround documentado via `OPENSSL_CONF`).

## Decisão provisória

Usar a assinatura ChatGPT que já existe. Não assinar/fazer upgrade nem habilitar API paga sem aprovação explícita.
