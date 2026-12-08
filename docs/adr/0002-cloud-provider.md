# ADR 0002 — Provedor cloud via assinatura

Status: **aceito (validar login e cota na Fase 3)** · 2026-12-06

## Decisão

**ChatGPT Plus (conta existente) via provider nativo `openai-codex` do Hermes.** A mesma conta é usada no Codex do T3 Code; a cota compartilhada (janela de 5 h + semanal) não é problema porque o uso de código é majoritariamente no Claude.

O cloud é **reserva**, não o motor: o projeto existe para extrair o máximo do modelo local (ADR 0003). Se tudo fosse para o cloud, bastaria usar o ChatGPT direto.

## Opções descartadas

| Opção | Motivo |
|---|---|
| Claude Pro | OAuth Anthropic no Hermes exige Claude Max + créditos extras; Pro não suportado. Contornos não oficiais estão fora. |
| Gemini via Antigravity | Integração não oficial; só reavaliar se o Codex falhar. |
| ChatGPT Go | Desnecessário: Plus já existe e dá acesso aos modelos maiores. |

## A validar na Fase 3

- Device code login (habilitar nas configurações de segurança do ChatGPT) e refresh por vários dias.
- Lista real de modelos da conta em `hermes model`.
- Tool calling, visão e delegação via `openai-codex`.
- Bug conhecido: `SSL: UNEXPECTED_EOF_WHILE_READING` no device login com OpenSSL 3.5+ (workaround via `OPENSSL_CONF`).

Nada de upgrade, API paga ou créditos sem aprovação explícita.

## Revisão 2026-12-08

O Filipe vai trocar o Plus pelo **ChatGPT Go** (não quer duas assinaturas de ~20 €). A ajuda da OpenAI lista o Go com acesso ao Codex, mas com "acesso limitado". O Codex Cloud talvez não esteja incluído; o Hermes não depende dele, porque usa o backend do Codex via OAuth.
Consequências: cota bem menor, o que reforça a ADR 0003 (o cloud é exceção). A validar na Fase 3, já no Go: login, modelos disponíveis e cota real. A Fase 3 fica adiada; o foco agora é exercitar só o modelo local.
