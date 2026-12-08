# Operação — comandos do dia a dia

Rodar de dentro do repo (`cd ~/Git/local-llm`). `make help` lista tudo.

## Ligar e desligar

Nada sobe sozinho no login: o assistente só roda quando é ligado.

| Quero… | Comando |
|---|---|
| Ligar tudo (oMLX + Hermes) | `make on` |
| Desligar tudo e liberar a memória | `make off` |
| Ver o estado | `make status` |

Com tudo desligado, as mensagens enviadas ao bot ficam guardadas no Telegram (até 24 h) e são respondidas no próximo `make on`.

## Modelo local (oMLX)

| Quero… | Comando | Efeito |
|---|---|---|
| Ver se está no ar e se o modelo está na memória | `make omlx-status` | servidor, CARREGADO/descarregado, memória |
| Liberar a memória agora, sem desligar | `make omlx-unload` | ~16 GB → ~1 GB; o próximo pedido recarrega (~6 s) |
| Deixar o modelo pronto antes de usar | `make omlx-load` | carrega os 15 GB já |
| Desligar só o servidor | `make omlx-stop` | tudo liberado; volta com `omlx-start` ou `make on` |
| Ligar só o servidor | `make omlx-start` | servidor sobe sem o modelo (carrega sob demanda) |
| Matar na hora (travou, Mac lento) | `make omlx-kill` | o launchd religa o servidor, sem o modelo; para parar de vez, `make omlx-stop` |
| Ver o log | `make omlx-logs` | `~/.local-llm/logs/omlx.log` |
| Painel web | http://127.0.0.1:8000/admin | só local; login com a chave em `~/.local-llm/omlx.key` |

Automático: o modelo sai da memória sozinho após **15 min sem uso** (`idle_timeout_seconds: 900` em `~/.local-llm/omlx/settings.json`).

Sem `make` (de qualquer pasta):
```sh
pkill -KILL -x omlx-server                                   # matar
launchctl bootout   gui/$(id -u)/com.local-llm.omlx           # desligar
launchctl bootstrap gui/$(id -u) ~/.local-llm/launchd/com.local-llm.omlx.plist  # ligar
```

## Agente (Hermes, Docker)

| Quero… | Comando |
|---|---|
| Subir / derrubar / reiniciar | `make up` / `make down` / `make restart` |
| Conversar no terminal | `make chat` |
| Pergunta rápida | `make ask Q="resuma /inbox/arquivo.md"` (imagem: `IMG=/inbox/x.png`) |
| Qualquer comando do Hermes | `make hermes A="tools list"` |
| Log do gateway | `make logs` |
| Memória do container, do oMLX e swap | `make stats` |
| Backup (memória, skills, cron, config, segredos) | `make backup` → `~/.local-llm/backups/` |

O agente só enxerga do Mac a pasta **`~/.local-llm/inbox`** (somente leitura, aparece como `/inbox`). Para ele ler um arquivo, copie para lá.

## Desempenho: o que esperar

- Na tomada: ~43 tokens/s; primeira resposta de uma sessão nova em ~10 s; as seguintes, mais rápidas (cache de prefixo).
- Na bateria com **Modo de Pouca Energia**: ~2,5× mais lento.
- O modelo usa 16–18 GB. A proteção de memória do oMLX está em `aggressive`: carrega mesmo com navegador e Docker abertos, comprimindo a memória dos outros apps. Se o Mac ficar lento: `make omlx-unload`.

## Onde fica cada coisa

| Caminho | Conteúdo |
|---|---|
| `~/.local-llm/omlx/` | modelo, cache KV em SSD (máx. 10 GB), settings do oMLX |
| `~/.local-llm/hermes/` | memória, skills, sessões, cron, `config.yaml`, `.env` |
| `~/.local-llm/omlx.key` | chave da API local do oMLX |
| `~/.local-llm/runtime/` | Python e venv do oMLX (gerenciados pelo uv) |
| `~/.local-llm/launchd/com.local-llm.omlx.plist` | job do launchd do oMLX (fora de `LaunchAgents`, por isso não sobe no login) |

Remover tudo: `make nuke`.
