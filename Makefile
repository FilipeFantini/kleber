# Tudo que instala algo passa por aqui. Ver README (princípio de isolamento).
# Raiz única: ~/.local-llm (runtime Python/uv, oMLX, modelos, dados do Hermes, segredos).
LLM_HOME     ?= $(HOME)/.local-llm
OMLX_VERSION ?= 0.8.5
OMLX_WHEEL   := omlx-$(OMLX_VERSION)-cp313-cp313-macosx_15_0_universal2.whl
OMLX_SHA256  ?= 435da683ba7d7ddefff139042b8efa8a1595be99dd5788527833b7f2010c8859
MODEL_REPO   ?= mlx-community/gemma-4-26B-A4B-it-qat-4bit
MODEL_DIR    := $(LLM_HOME)/omlx/models/$(notdir $(MODEL_REPO))
PLIST        := $(LLM_HOME)/launchd/com.local-llm.omlx.plist
PY           := $(LLM_HOME)/runtime/uv-tools/omlx/bin/python
COMPOSE      := docker compose -f deploy/mac/compose.yaml

# uv/HF isolados dentro de LLM_HOME (nada em ~/.local/share/uv ou ~/.cache/huggingface)
export LLM_HOME
export UV_TOOL_DIR           := $(LLM_HOME)/runtime/uv-tools
export UV_TOOL_BIN_DIR       := $(LLM_HOME)/bin
export UV_PYTHON_INSTALL_DIR := $(LLM_HOME)/runtime/python
export UV_CACHE_DIR          := $(LLM_HOME)/runtime/uv-cache
export HF_HOME               := $(LLM_HOME)/runtime/hf
export HF_HUB_DISABLE_TELEMETRY := 1

.PHONY: help
help: ## lista os alvos
	@grep -E '^[a-z0-9-]+:.*## ' $(MAKEFILE_LIST) | awk -F':.*## ' '{printf "  %-18s %s\n", $$1, $$2}'

# ---------- liga/desliga (nada sobe sozinho no login) ----------
.PHONY: on off status warmup
on: omlx-start up warmup ## liga tudo: oMLX + Hermes (mensagens pendentes do Telegram são respondidas)

warmup: ## carrega o modelo e aquece o cache do prompt do Hermes (1ª resposta real ~8 s)
	@for i in $$(seq 60); do curl -sf -o /dev/null http://127.0.0.1:8000/health && break; sleep 1; done; \
	  curl -sf -o /dev/null http://127.0.0.1:8000/health || { echo "  oMLX não respondeu; veja make omlx-logs"; exit 1; }
	@$(MAKE) -s omlx-load | grep -q '"status":"ok"' && echo "  pronto: modelo carregado" || { echo "  modelo não carregou; veja make omlx-logs"; exit 1; }

off: down omlx-stop ## desliga tudo e libera a memória

status: omlx-status ## estado do oMLX, do modelo e do Hermes
	@s=$$(docker ps --filter name=^hermes$$ --format '{{.Status}}'); echo "  Hermes: $${s:-parado}"

# ---------- oMLX + modelo (nativo, sem Homebrew) ----------
.PHONY: omlx-install model-pull omlx-service omlx-start omlx-stop omlx-unload omlx-load omlx-kill omlx-logs omlx-status bench omlx-uninstall
omlx-install: ## instala oMLX (wheel oficial fixada + sha256) num venv uv isolado
	@mkdir -p $(LLM_HOME)/runtime/dl && chmod 700 $(LLM_HOME)
	gh release download v$(OMLX_VERSION) -R jundot/omlx -p '$(OMLX_WHEEL)' -D $(LLM_HOME)/runtime/dl --clobber
	echo "$(OMLX_SHA256)  $(LLM_HOME)/runtime/dl/$(OMLX_WHEEL)" | shasum -a 256 -c
	uv tool install --force --python 3.13 --managed-python $(LLM_HOME)/runtime/dl/$(OMLX_WHEEL)
	uv cache clean
	@test -s $(LLM_HOME)/omlx.key || (umask 077; openssl rand -hex 32 > $(LLM_HOME)/omlx.key)

model-pull: ## baixa o Gemma (~15 GB) para ~/.local-llm/omlx/models
	uvx --from huggingface_hub hf download $(MODEL_REPO) --local-dir $(MODEL_DIR)

omlx-service: ## instala o job do launchd em ~/.local-llm/launchd (fora de LaunchAgents: não sobe no login)
	@mkdir -p $(LLM_HOME)/bin $(LLM_HOME)/logs $(LLM_HOME)/launchd
	install -m 755 scripts/omlx-run.sh $(LLM_HOME)/bin/omlx-run
	sed "s|__LLM_HOME__|$(LLM_HOME)|g" deploy/mac/com.local-llm.omlx.plist > $(PLIST)

omlx-start: ## liga o servidor oMLX (o modelo carrega no 1º pedido)
	@for i in 1 2 3 4 5; do \
	  launchctl print gui/$$(id -u)/com.local-llm.omlx >/dev/null 2>&1 && exit 0; \
	  launchctl bootstrap gui/$$(id -u) $(PLIST) 2>/dev/null && exit 0; sleep 2; \
	done; echo "  não consegui ligar o oMLX"; exit 1

omlx-stop: ## desliga o servidor e libera toda a memória
	@launchctl bootout gui/$$(id -u)/com.local-llm.omlx 2>/dev/null || true
	@for i in $$(seq 15); do launchctl print gui/$$(id -u)/com.local-llm.omlx >/dev/null 2>&1 || exit 0; sleep 1; done

omlx-unload: ## tira o modelo da memória, servidor continua no ar (~16 GB -> ~1 GB)
	@curl -s -X POST -H "Authorization: Bearer $$(cat $(LLM_HOME)/omlx.key)" http://127.0.0.1:8000/v1/models/$(notdir $(MODEL_REPO))/unload; echo

omlx-load: ## pré-carrega o modelo (evita a espera do 1º pedido)
	@curl -s -X POST -H "Authorization: Bearer $$(cat $(LLM_HOME)/omlx.key)" http://127.0.0.1:8000/v1/models/$(notdir $(MODEL_REPO))/load; echo

omlx-kill: ## emergência: mata o processo na hora (launchd religa o servidor, sem modelo)
	-pkill -KILL -x omlx-server

omlx-logs: ## acompanha o log do oMLX
	tail -f $(LLM_HOME)/logs/omlx.log

omlx-status: ## servidor no ar? modelo carregado? memória
	@launchctl print gui/$$(id -u)/com.local-llm.omlx 2>/dev/null | grep -m2 -E '^[[:space:]]+(state|pid) =' || echo "servidor parado"
	@$(PY) -I scripts/omlx_status.py

bench: ## benchmark da Fase 1 (TTFT, tok/s, tools, visão) -> stdout JSON
	$(PY) -I scripts/bench_omlx.py $(ARGS)

omlx-uninstall: ## remove serviço e runtime do oMLX (modelos ficam em ~/.local-llm/omlx/models)
	-launchctl bootout gui/$$(id -u)/com.local-llm.omlx
	-rm -f $(PLIST) $(LLM_HOME)/bin/omlx-run
	-rm -f $(HOME)/Library/LaunchAgents/com.local-llm.omlx.plist   # local antigo (antes do liga/desliga manual)
	-uv tool uninstall omlx
	-rm -rf $(HOME)/.omlx   # shim que o oMLX publica sozinho

# ---------- Hermes (Docker) ----------
.PHONY: hermes-init hermes-setup up down restart logs chat ask hermes hermes-uninstall
hermes-init: ## cria ~/.local-llm/hermes e renderiza config/.env a partir dos templates
	scripts/hermes-init.sh

hermes-setup: ## wizard interativo do Hermes (com o gateway rodando)
	docker exec -it -u hermes hermes hermes setup

up: ## sobe o gateway do Hermes
	$(COMPOSE) up -d

down: ## derruba o gateway
	$(COMPOSE) down

restart: ## reinicia o gateway (relê config.yaml/.env)
	$(COMPOSE) restart

logs: ## logs do gateway
	$(COMPOSE) logs -f --tail=100

chat: ## chat interativo com o Hermes (TUI) no container em execução
	docker exec -it -u hermes hermes hermes

ask: ## pergunta única: make ask Q="..."  (IMG=/inbox/x.png opcional)
	@docker exec -u hermes hermes hermes chat -Q $(if $(IMG),--image $(IMG)) -q "$(Q)" 2>&1 | grep -vE 'install out of sync|^session_id'

hermes: ## qualquer subcomando: make hermes A="tools list"
	@docker exec -it -u hermes hermes hermes $(A)

hermes-uninstall: ## remove container e imagem (dados ficam em ~/.local-llm/hermes)
	-$(COMPOSE) down --rmi all

# ---------- Operação ----------
.PHONY: backup stats nuke
backup: ## snapshot de ~/.local-llm/hermes
	scripts/backup.sh

stats: ## memória do container, do oMLX e do sistema
	-@docker stats --no-stream hermes 2>/dev/null
	-@p=$$(pgrep -x omlx-server) && footprint -p $$p | head -2 | tail -1
	@sysctl -n vm.swapusage; memory_pressure | tail -1

nuke: omlx-uninstall hermes-uninstall ## remove TUDO, inclusive modelos e dados (pede confirmação)
	@read -p "Apagar $(LLM_HOME) inteiro (modelos, memória, segredos)? [digite APAGAR] " a; \
	  [ "$$a" = APAGAR ] && rm -rf $(LLM_HOME) && echo removido || echo cancelado
