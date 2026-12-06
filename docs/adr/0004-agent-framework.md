# ADR 0004 — Framework de agente: Hermes Agent

Status: **aceito** · 2026-12-06

## Requisitos que mais pesam

Gateway Telegram nativo, cron, memória persistente, skills, OAuth de assinatura ChatGPT, endpoint local OpenAI-compatible, imagem Docker arm64 leve o bastante para 2 GB, controle real de ferramentas/aprovações.

## Opções

| Opção | Prós | Contras |
|---|---|---|
| **Hermes Agent** | Tudo acima nativo; skills no formato agentskills (a skill `filipe-writing` é `SKILL.md`, entra sem conversão); `fallback_providers`, `auxiliary.*` e `delegation` separados (dá para garantir local-only por config); imagem oficial arm64; oMLX tem integração `omlx launch hermes` | Mínimo de 64K de contexto fixo; projeto muito rápido (releases quase diárias, regressões reportadas) → precisa fixar versão; superfície grande |
| OpenClaw | Ecossistema maior | Node, mais pesado; histórico de segurança pior (auditoria jan/2026: 512 vulnerabilidades, 8 críticas; skills maliciosas no marketplace); sandbox desligada por padrão |
| Próprio (Pydantic AI / LangGraph + bot Telegram) | Controle total, mínimo | Reimplementar memória, cron, gateway, aprovações, compressão — meses de trabalho para chegar no que o Hermes já tem |
| Open WebUI / LibreChat | UI boa via Tailscale | São interfaces de chat, não agentes com cron/memória/gateway |

## Decisão

Hermes, com custo de saída baixo por construção: modelo atrás de endpoint OpenAI-compatible, skills em formato aberto, dados num único diretório.

## Mitigações

- Fixar a tag da imagem (`X.Y.Z`), nunca `latest`; atualizar deliberadamente com `make backup` antes.
- Revisar qualquer plugin/skill de terceiro antes de instalar.
- Reavaliar se o mínimo de 64K ou regressões travarem o uso local.
