# Tudo que instala algo passa por aqui. Ver README (princípio de isolamento).
# Raiz única: ~/.local-llm (runtime Python/uv, oMLX, modelos, dados do Hermes, segredos).
LLM_HOME     ?= $(HOME)/.local-llm
OMLX_VERSION ?= 0.8.5
OMLX_WHEEL   := omlx-$(OMLX_VERSION)-cp313-cp313-macosx_15_0_universal2.whl
OMLX_SHA256  ?= 435da683ba7d7ddefff139042b8efa8a1595be99dd5788527833b7f2010c8859
MODEL_REPO   ?= mlx-community/gemma-4-26B-A4B-it-qat-4bit
MODEL_DIR    := $(LLM_HOME)/omlx/models/$(notdir $(MODEL_REPO))
PLIST        := $(HOME)/Library/LaunchAgents/com.local-llm.omlx.plist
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

# ---------- oMLX + modelo (nativo, sem Homebrew) ----------
.PHONY: omlx-install model-pull omlx-service omlx-start omlx-stop omlx-status bench omlx-uninstall
omlx-install: ## instala oMLX (wheel oficial fixada + sha256) num venv uv isolado
	@mkdir -p $(LLM_HOME)/runtime/dl && chmod 700 $(LLM_HOME)
	gh release download v$(OMLX_VERSION) -R jundot/omlx -p '$(OMLX_WHEEL)' -D $(LLM_HOME)/runtime/dl --clobber
	echo "$(OMLX_SHA256)  $(LLM_HOME)/runtime/dl/$(OMLX_WHEEL)" | shasum -a 256 -c
	uv tool install --force --python 3.13 --managed-python $(LLM_HOME)/runtime/dl/$(OMLX_WHEEL)
	uv cache clean
	@test -s $(LLM_HOME)/omlx.key || (umask 077; openssl rand -hex 32 > $(LLM_HOME)/omlx.key)

model-pull: ## baixa o Gemma (~15 GB) para ~/.local-llm/omlx/models
	uvx --from huggingface_hub hf download $(MODEL_REPO) --local-dir $(MODEL_DIR)

omlx-service: ## instala o LaunchAgent (sobe no login, modelo carrega sob demanda)
	@mkdir -p $(LLM_HOME)/bin $(LLM_HOME)/logs
	install -m 755 scripts/omlx-run.sh $(LLM_HOME)/bin/omlx-run
	sed "s|__LLM_HOME__|$(LLM_HOME)|g" deploy/mac/com.local-llm.omlx.plist > $(PLIST)
	launchctl bootstrap gui/$$(id -u) $(PLIST)

omlx-start: ## inicia o serviço
	launchctl kickstart gui/$$(id -u)/com.local-llm.omlx

omlx-stop: ## para o serviço (libera toda a memória)
	-launchctl kill TERM gui/$$(id -u)/com.local-llm.omlx

omlx-status: ## estado, modelos e memória
	@launchctl print gui/$$(id -u)/com.local-llm.omlx 2>/dev/null | grep -E 'state|pid' || echo "serviço não instalado"
	@curl -s -H "Authorization: Bearer $$(cat $(LLM_HOME)/omlx.key)" http://127.0.0.1:8000/v1/models | python3 -m json.tool
	@p=$$(pgrep -x omlx-server) && footprint -p $$p | head -2 | tail -1 || true

bench: ## benchmark da Fase 1 (TTFT, tok/s, tools, visão) -> stdout JSON
	$(PY) -I scripts/bench_omlx.py $(ARGS)

omlx-uninstall: ## remove serviço e runtime do oMLX (modelos ficam em ~/.local-llm/omlx/models)
	-launchctl bootout gui/$$(id -u)/com.local-llm.omlx
	-rm -f $(PLIST) $(LLM_HOME)/bin/omlx-run
	-uv tool uninstall omlx
	-rm -rf $(HOME)/.omlx   # shim que o oMLX publica sozinho

# ---------- Hermes (Docker) ----------
.PHONY: hermes-init hermes-setup up down logs shell hermes-uninstall
hermes-init: ## cria ~/.local-llm/hermes e renderiza config/.env a partir dos templates
	scripts/hermes-init.sh

hermes-setup: hermes-init ## wizard interativo do Hermes dentro do container
	$(COMPOSE) run --rm hermes setup

up: ## sobe o gateway do Hermes
	$(COMPOSE) up -d

down: ## derruba o gateway
	$(COMPOSE) down

logs: ## logs do gateway
	$(COMPOSE) logs -f --tail=100

shell: ## CLI do Hermes no container em execução
	docker exec -it hermes /opt/hermes/.venv/bin/hermes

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
