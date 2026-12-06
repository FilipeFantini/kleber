# local-llm

Assistente pessoal local-first: **Hermes Agent** (orquestração) + **oMLX** servindo
**Gemma 4 26B-A4B QAT 4-bit** no MacBook Air M5, com escalonamento controlado para um
modelo cloud via assinatura (Codex OAuth) e acesso pelo iPhone via Telegram.

Status: **Fase 0 — decisões e esqueleto.** Nada instalado ainda. Ver [docs/plan.md](docs/plan.md).

## Princípio de isolamento

Tudo que for instalado tem que ser removível com poucos comandos, sem resíduo espalhado.

| Componente | Onde roda | Onde fica no disco | Como remover |
|---|---|---|---|
| oMLX + Gemma | nativo (Metal), via Homebrew + `brew services` | `~/.omlx/` (modelos, cache SSD, settings, logs) | `make omlx-uninstall` |
| Hermes Agent | container Docker (`deploy/mac/compose.yaml`) | `~/.local-llm/hermes/` (memória, skills, cron, config, secrets) | `make hermes-uninstall` |
| Backups | — | `~/.local-llm/backups/` | `rm -rf ~/.local-llm` |
| Este repo | — | templates e scripts, **sem segredos nem dados** | — |

Por que o Hermes em Docker mesmo no Mac:
- nada de Python/Node/Chromium do Hermes no sistema;
- as ferramentas de terminal/arquivo do agente só enxergam o que for montado no container (fronteira real de permissão, não só instrução no prompt);
- `mem_limit: 2g` no container mede na prática se uma VPS de 2 GB aguenta;
- migrar para VPS = copiar `~/.local-llm/hermes/` e subir o mesmo compose.

O modelo não vai para Docker (precisa de Metal/memória unificada).

## Layout

```
config/hermes/   config.yaml e .env de exemplo (renderizados para ~/.local-llm/hermes)
config/omlx/     notas/ajustes do oMLX
deploy/mac/      compose do Hermes no Mac
deploy/vps/      (futuro) compose/manifest para VPS
docs/adr/        decisões de arquitetura
docs/results/    medições e resultados de testes de aceitação
scripts/         scripts usados pelo Makefile
tests/acceptance roteiros dos testes de aceitação
```

## Uso

```sh
make help
```
