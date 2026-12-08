# Plano

Cada fase termina num **gate** com critério medível; resultado vai para `docs/results/`.
Nada pago, nenhuma conta com escrita e nada exposto publicamente sem aprovação explícita.

| Fase | Entrega | Gate |
|---|---|---|
| 0 | Repo, ADRs, templates | Revisão do Filipe |
| 1 ✅ | oMLX + Gemma no Mac, benchmark | Memória, TTFT, tok/s, tool calling e visão medidos (ver abaixo) |
| 2 ✅ | Hermes em Docker → oMLX (só local) | Chat, tool call, visão, memória entre sessões; RAM do container medida |
| 3 ⏸ | Codex OAuth (ChatGPT Go), adiada: foco no local | Login, refresh, delegação de 1 tarefa; cota observada |
| 4 🟡 | Telegram (threads, allowlist) + liga/desliga manual (`make on/off`) | Texto ✅ (com threads); falta imagem, PDF e notificação de cron pelo iPhone |
| 5 | Roteamento/privacidade, skill de escrita, busca web | Modos local/auto/cloud; teste de prompt injection |
| 6 | Gmail + Calendar (somente leitura) | Fluxo agenda → rascunho de email |
| 7 | Reavaliar VPS com dados reais | ADR 0001 revisado |

## Fase 1 — o que medir

- RAM real (não tamanho do arquivo): idle carregado, durante prefill de 32K e 64K, pico.
- TTFT frio (carregar modelo) e quente; prefill tok/s; geração tok/s.
- Throttling: 10 min de carga contínua, ver se tok/s cai.
- Tool calling: formato `<start_function_call>` do Gemma → `tool_calls` OpenAI corretos, streaming e não-streaming.
- Visão: screenshot via `/v1/chat/completions` com imagem base64.
- Pensamento (thinking) on/off via chat template kwargs.

## Estimativa de memória (a validar)

Pesos: **15,6 GB** em disco. KV cache é pequeno nesse modelo (25 de 30 camadas usam janela deslizante de 1024; as 5 globais têm 2 KV heads): ~1–1,5 GB a 64K, ~2–3 GB a 128K (bf16).
Total esperado: **~17–19 GB**. A meta de 12–15 GB do briefing original é inviável com qualquer modelo de 26B em 4 bits; a meta realista é "≤ 19 GB sem swap sustentado". Dá para usar 128K de contexto quase de graça.

## Questões em aberto (do briefing) — status

| # | Questão | Status |
|---|---|---|
| 1 | Gemma QAT × oMLX × Hermes (visão + tools) | Fase 1–2. oMLX tem parser Gemma; Gemma não aparece na lista de VLMs do README → testar |
| 2 | Contexto vs memória | Estimado acima; medir na Fase 1 |
| 3 | ChatGPT Go via OAuth | Fase 3 (ADR 0002) |
| 4 | Melhor modelo cloud no plano | Fase 3 |
| 5 | Delegação preserva tools/aprovações? | Doc: filho recebe só `goal`+`context`, herda toolsets, sem `memory`/`send_message`. Testar Fase 3 |
| 6 | Mecanismo de roteamento | ADR 0003 |
| 7 | VPS 2 GB basta? | Doc oficial: 1 GB mín., 2 GB com browser. Medir com `mem_limit: 2g` na Fase 2 |
| 8 | Ferramentas pesadas no Mac com Hermes na VPS | Só se Fase 7 escolher VPS |
| 9 | Sono/rede/unload | Liga/desliga manual; `sleep 0` já ativo no pmset; unload após 15 min ocioso |
| 10 | Desktop + Telegram na mesma instância | Fase 4 |
| 11 | Docs locais vistos da VPS | Só se VPS |
| 12 | Gmail/Calendar | Fase 6 |
| 13 | Bloqueio estrito de cloud | ADR 0003 (profile sem credencial) |
| 14 | Recursos idle/pico | Fases 1–2 |
