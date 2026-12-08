# kleber

Assistente pessoal local-first: **Hermes Agent** (orquestração) + **oMLX** servindo
**Gemma 4 26B-A4B QAT 4-bit** no MacBook Air M5, com escalonamento controlado para um
modelo cloud via assinatura do ChatGPT (Codex OAuth) e acesso pelo iPhone via Telegram.

Status: **Fases 1–2 concluídas; Telegram no ar (Fase 4 em andamento).** Liga e desliga com `make on` / `make off`. Comandos do dia a dia: [docs/operations.md](docs/operations.md). Ver [docs/plan.md](docs/plan.md) e [docs/results/](docs/results/).

## Princípio de isolamento

Tudo que for instalado tem que ser removível com poucos comandos, sem resíduo espalhado.

Raiz única: **`~/.local-llm`** (700). `make nuke` remove tudo.

| Componente | Onde roda | Onde fica no disco | Como remover |
|---|---|---|---|
| Python + oMLX | nativo (Metal); wheel oficial fixada (sha256) num venv do `uv`; LaunchAgent próprio | `~/.local-llm/runtime/`, `~/.local-llm/bin/` | `make omlx-uninstall` |
| Modelo + cache KV em SSD + settings | — | `~/.local-llm/omlx/` (`--base-path`) | `rm -rf ~/.local-llm/omlx` |
| Hermes Agent | container Docker (`deploy/mac/compose.yaml`) | `~/.local-llm/hermes/` (memória, skills, cron, config, segredos) | `make hermes-uninstall` |
| Segredos locais | — | `~/.local-llm/omlx.key`, `hermes/.env`, `hermes/auth.json` (600) | — |
| Este repo | — | templates e scripts, **sem segredos nem dados** | — |

Fora da raiz, só um shim que o oMLX cria em `~/.omlx/bin` (removido por `make omlx-uninstall`). O job do launchd fica em `~/.local-llm/launchd`, fora de `LaunchAgents`: nada sobe no login, liga e desliga com `make on` / `make off`. Sem Homebrew: a fórmula do oMLX puxaria `rust` e `python@3.11` para o sistema.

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
