# ADR 0004 — Framework de agente: Hermes Agent

Status: **aceito** · 2026-12-06

## Requisitos que mais pesam

Gateway do Telegram nativo, cron, memória persistente, skills, OAuth da assinatura do ChatGPT, endpoint local compatível com a API da OpenAI, imagem Docker arm64 leve o bastante para 2 GB e controle real de ferramentas e aprovações.

## Opções

| Opção | Prós | Contras |
|---|---|---|
| **Hermes Agent** | Tudo acima é nativo. As skills seguem o formato agentskills (uma skill em `SKILL.md` entra sem conversão). `fallback_providers`, `auxiliary.*` e `delegation` são separados, o que permite garantir o local-only por configuração. Tem imagem oficial arm64, e o oMLX tem integração própria (`omlx launch hermes`) | Mínimo de 64K de contexto fixo. O projeto anda muito rápido (releases quase diárias, com regressões reportadas), então a versão precisa ser fixada. Superfície grande |
| OpenClaw | Ecossistema maior | Node e mais pesado. Histórico de segurança pior (auditoria de jan/2026: 512 vulnerabilidades, 8 críticas; skills maliciosas no marketplace). Sandbox desligada por padrão |
| Próprio (Pydantic AI / LangGraph + bot do Telegram) | Controle total, mínimo | Seria preciso reimplementar memória, cron, gateway, aprovações e compressão, ou seja, meses de trabalho para chegar no que o Hermes já entrega |
| Open WebUI / LibreChat | Boa interface via Tailscale | São interfaces de chat, não agentes com cron, memória e gateway |

## Decisão

Hermes. O custo de saída é baixo por construção: o modelo fica atrás de um endpoint compatível com a OpenAI, as skills estão num formato aberto e os dados ficam num único diretório.

## Mitigações

- A tag da imagem é fixada (`vX.Y.Z`), nunca `latest`, e a atualização é feita de forma deliberada, sempre com `make backup` antes.
- Qualquer plugin ou skill de terceiros é revisado antes da instalação.
- A escolha será reavaliada se o mínimo de 64K ou as regressões travarem o uso local.
