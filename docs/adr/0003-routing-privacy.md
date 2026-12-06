# ADR 0003 — Roteamento de modelos e privacidade

Status: **rascunho — fechar na Fase 5** · 2026-12-06

## Princípios

0. **Objetivo do projeto: maximizar o uso do LLM local.** Cada ida ao cloud é exceção justificada e registrada. Métrica de sucesso: % de pedidos atendidos localmente.
1. **Local por padrão.** Com o Mac disponível, Gemma responde tudo que não for explicitamente escalado. Antes de escalar, esgotar ajustes locais (thinking ligado, prompt/skill melhor, mais contexto).
1b. **Mac indisponível (fase VPS):** o cloud atende para manter o agente acessível, exceto pedidos/conteúdos marcados como local-only, que são recusados ou enfileirados até o Mac voltar.
2. **Escalonamento explícito, não silencioso.** Fallback de disponibilidade ≠ escalonamento por qualidade. Uma falha do oMLX nunca manda dados para o cloud sem a política permitir.
3. **Sem roteador cloud** (descartada a abordagem "cloud classifica"): custa cota, latência e manda o conteúdo para fora só para decidir.
4. **Preferir mecanismos nativos do Hermes** antes de qualquer código próprio.

## Mecanismos nativos disponíveis (confirmados na doc)

| Necessidade | Mecanismo |
|---|---|
| Troca manual | `/model` no chat (CLI e Telegram) |
| Delegar tarefa difícil ao cloud | `delegate_task` + `delegation.provider/model` apontando para `openai-codex` |
| Fallback por indisponibilidade | `fallback_providers` (por turno, no máx. 1×/turno) |
| Tarefas auxiliares (visão, compressão, títulos, aprovação) | `auxiliary.<task>.provider` — **por padrão vão para o modelo principal**, mas o `fallback_chain` e o `fallback_providers` podem levar para o cloud |
| Cron | `cron.model` / `cron.model_provider` (jobs fixados não herdam fallback) |
| Perfis isolados | profiles do Hermes (`HERMES_HOME` separado) |

## Modos propostos (via profiles do Hermes)

| Modo | Implementação |
|---|---|
| **Local only** | profile `local`: `fallback_providers: []`, `delegation.fallback_providers: []`, `auxiliary.*` fixados no oMLX sem `fallback_chain`, sem credencial `openai-codex` no `auth.json` desse profile. Garantia por ausência de credencial, não por instrução. |
| **Automático** (padrão) | Gemma principal; delegação para Codex permitida; sem `fallback_providers` para cloud (Mac fora = erro visível, não vazamento). |
| **Cloud preferido** | `/model` para Codex na sessão. |
| **Manual** | `/model` a qualquer momento. |

Questão aberta: profiles compartilham ou não memória/skills? Se não compartilharem, "local only" vira um agente separado — avaliar na Fase 5.

## Registro

Usar `logs/tool_calls.log` e `/usage` do Hermes para saber qual modelo atendeu; só criar log próprio se isso não bastar. Logs não podem conter conteúdo de documentos.
