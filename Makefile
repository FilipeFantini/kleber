# Tudo que instala algo passa por aqui. Ver README (princípio de isolamento).
LLM_HOME   ?= $(HOME)/.local-llm
OMLX_HOME  ?= $(HOME)/.omlx
MODEL_REPO ?= mlx-community/gemma-4-26B-A4B-it-qat-4bit
MODEL_DIR  := $(OMLX_HOME)/models/$(notdir $(MODEL_REPO))
COMPOSE    := LLM_HOME=$(LLM_HOME) docker compose -f deploy/mac/compose.yaml
export LLM_HOME

.PHONY: help
help: ## lista os alvos
	@grep -E '^[a-z0-9-]+:.*## ' $(MAKEFILE_LIST) | awk -F':.*## ' '{printf "  %-20s %s\n", $$1, $$2}'

# ---------- Fase 1: oMLX + modelo (nativo) ----------
.PHONY: omlx-install model-pull omlx-start omlx-stop omlx-status omlx-uninstall
omlx-install: ## instala oMLX via Homebrew (tap oficial)
	brew tap jundot/omlx https://github.com/jundot/omlx
	brew install jundot/omlx/omlx

model-pull: ## baixa o Gemma (~15,6 GB) direto para ~/.omlx/models, sem cache global do HF
	HF_HOME=$(OMLX_HOME)/hf uvx --from huggingface_hub hf download $(MODEL_REPO) --local-dir $(MODEL_DIR)

omlx-start: ## sobe o oMLX como serviço (launchd via brew services)
	scripts/omlx-configure.sh
	brew services start omlx

omlx-stop: ## para o oMLX e libera a memória
	brew services stop omlx

omlx-status: ## estado do serviço e modelos expostos
	brew services info omlx
	@curl -s -H "Authorization: Bearer $$(cat $(LLM_HOME)/omlx.key)" http://127.0.0.1:8000/v1/models | python3 -m json.tool

omlx-uninstall: ## remove oMLX, modelos e cache
	-brew services stop omlx
	-brew uninstall omlx
	-brew untap jundot/omlx
	@echo "Para apagar modelos/cache: rm -rf $(OMLX_HOME)"

# ---------- Fase 2: Hermes (Docker) ----------
.PHONY: hermes-init hermes-setup up down logs shell hermes-uninstall
hermes-init: ## cria ~/.local-llm e renderiza config/.env a partir dos templates
	scripts/hermes-init.sh

hermes-setup: hermes-init ## wizard interativo do Hermes dentro do container
	docker run -it --rm -v $(LLM_HOME)/hermes:/opt/data nousresearch/hermes-agent:stable setup

up: ## sobe o gateway do Hermes
	$(COMPOSE) up -d

down: ## derruba o gateway
	$(COMPOSE) down

logs: ## logs do gateway
	$(COMPOSE) logs -f --tail=100

shell: ## CLI do Hermes no container em execução
	docker exec -it hermes /opt/hermes/.venv/bin/hermes

hermes-uninstall: ## remove container e imagem (dados ficam em ~/.local-llm)
	-$(COMPOSE) down
	-docker rmi nousresearch/hermes-agent:stable

# ---------- Operação ----------
.PHONY: backup stats
backup: ## snapshot de ~/.local-llm/hermes (sem parar se o gateway estiver ocioso)
	scripts/backup.sh

stats: ## RAM do container e do oMLX
	-docker stats --no-stream hermes
	@ps -axo rss,comm | awk '/omlx|python/ {printf "%6.1f GB  %s\n", $$1/1048576, $$2}' | sort -rn | head -5
	@memory_pressure | tail -1
