# Fase 2 — Hermes v0.23.6 (Docker) → oMLX local

Data: 2026-12-06 · na tomada · Docker Desktop com VM de 4 GB (compartilhada com outros containers)

## Resultado: ✅ gate aprovado

| Teste | Resultado | Tempo ponta a ponta |
|---|---|---|
| Container → oMLX via `host.docker.internal` (oMLX só em loopback) | ✅ | — |
| Chat simples | ✅ | ~12 s (inclui boot do container one-shot) |
| Tool calling: ler `/inbox/reuniao.md` e extrair decisões/responsáveis/pendências | ✅ correto, sem inventar | 11 s |
| Visão: fatura PNG (valor, vencimento, status) | ✅ | 10 s |
| Memória entre sessões (preferências → `memories/USER.md`) | ✅ recuperou em sessão nova | — |

## Recursos

| Medida | Valor |
|---|---|
| Container ocioso (gateway + cron) | **329 MB** |
| Pico observado em tarefas com tools | **426 MB** |
| Limite configurado | 2 GB (`mem_limit`) |
| Imagem | 4,4 GB em disco (inclui Chromium do Playwright) |
| Prompt fixo do Hermes (system + tools) | ~10,5K tokens, reaproveitado do cache entre sessões (`cached=10415`) |

**Implicação para a VPS:** sem browser, o Hermes cabe com folga numa VPS de 2 GB.

## Ajustes feitos

- Imagem fixada em `v0.23.6` (tags de versão usam prefixo `v`).
- Toolsets desligados: `image_gen` e `tts` (mandariam dados para serviços cloud), `browser` e `computer_use`. A allowlist está em `config/hermes/config.yaml.tmpl`.
- Comandos de CLI via `docker exec -u hermes` no gateway em execução. `docker compose run` sobe outro gateway no mesmo diretório de dados, o que a doc proíbe.

## Observações

- Aviso cosmético em todo comando: `install out of sync (pnpm…)`. Vem da imagem oficial e é filtrado nos alvos do Makefile.
- O Hermes avisa que `context_length: 65536` sobrescreve os 256K anunciados. É intencional: é o `max_context_window` configurado no oMLX.
- Ainda falta: PDF (Fase 2b, junto com a skill de documentos) e o backend da ferramenta `web` (Fase 5).

## 2026-12-08 — memory guard `balanced` → `aggressive`

Com um navegador pesado aberto (~7,5 GB) e a VM do Docker (~4,7 GB), o `balanced` calculou um teto de 13,98 GB e recusou o modelo (15,26 GB): HTTP 507 para o Hermes.
Com `aggressive` (reserva de 1,5–4 GB; pode comprimir metade da memória ativa dos outros apps), o modelo carregou com tudo aberto:

| Medida | Valor |
|---|---|
| Swap após carregar + 2 pedidos | 273 MB |
| Memória livre (memory_pressure) | 28% |
| Pedido frio após reiniciar o oMLX (bateria, Pouca Energia) | 29 s |
| Pedido seguinte (cache de prefixo) | 8 s |

Se o Mac ficar lento: `make omlx-unload`. Para voltar: trocar o tier em `scripts/omlx-run.sh` e em `~/.local-llm/omlx/settings.json`.
