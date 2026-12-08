# ADR 0003 — Roteamento de modelos e privacidade

Status: **rascunho — fechar na Fase 5** · 2026-12-06

## Princípios

0. **O objetivo do projeto é maximizar o uso do LLM local.** Cada ida ao cloud é uma exceção justificada e registrada. A métrica de sucesso é a % de pedidos atendidos localmente.
1. **Local por padrão.** Com o Mac disponível, o Gemma responde tudo que não for explicitamente escalado. Antes de escalar, os ajustes locais devem ser esgotados (thinking ligado, um prompt ou skill melhor, mais contexto).
1b. **Mac indisponível (fase VPS):** o cloud atende para manter o agente acessível, exceto pedidos ou conteúdos marcados como local-only, que são recusados ou enfileirados até o Mac voltar.
2. **Escalonamento explícito, nunca silencioso.** Fallback por disponibilidade é diferente de escalonamento por qualidade. Uma falha do oMLX nunca manda dados para o cloud sem que a política permita.
3. **Sem roteador cloud.** A abordagem de deixar o cloud classificar os pedidos foi descartada, porque custa cota e latência e, além disso, manda o conteúdo para fora só para decidir para onde ele vai.
4. **Mecanismos nativos do Hermes vêm antes** de qualquer código próprio.

## Mecanismos nativos disponíveis (confirmados na doc)

| Necessidade | Mecanismo |
|---|---|
| Troca manual | `/model` no chat (CLI e Telegram) |
| Delegar uma tarefa difícil ao cloud | `delegate_task` + `delegation.provider/model` apontando para `openai-codex` |
| Fallback por indisponibilidade | `fallback_providers` (por turno, no máximo 1× por turno) |
| Tarefas auxiliares (visão, compressão, títulos, aprovação) | `auxiliary.<task>.provider`. **Por padrão vão para o modelo principal**, mas o `fallback_chain` e o `fallback_providers` podem levá-las para o cloud |
| Cron | `cron.model` / `cron.model_provider` (jobs fixados não herdam fallback) |
| Perfis isolados | profiles do Hermes (`HERMES_HOME` separado) |

## Modos propostos (via profiles do Hermes)

| Modo | Implementação |
|---|---|
| **Local only** | Profile `local` com `fallback_providers: []`, `delegation.fallback_providers: []`, `auxiliary.*` fixados no oMLX sem `fallback_chain` e sem credencial `openai-codex` no `auth.json`. A garantia vem da ausência da credencial, não de uma instrução ao modelo. |
| **Automático** (padrão) | Gemma como principal, delegação para o Codex permitida e nenhum `fallback_providers` apontando para o cloud. Ou seja, com o Mac fora o erro fica visível, sem vazamento. |
| **Cloud preferido** | `/model` para o Codex na sessão. |
| **Manual** | `/model` a qualquer momento. |

Questão em aberto: os profiles compartilham memória e skills? Se não compartilharem, o "local only" vira um agente separado. Isso será avaliado na Fase 5.

## Registro

O `logs/tool_calls.log` e o `/usage` do Hermes devem bastar para saber qual modelo atendeu cada pedido; um log próprio só será criado se não bastarem. Em nenhum caso os logs podem conter o conteúdo dos documentos.
