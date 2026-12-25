# Everything that installs something goes through here. See README (isolation principle).
# Single root: ~/.local-llm (Python/uv runtime, oMLX, models, runs, secrets).
LLM_HOME     ?= $(HOME)/.local-llm
OMLX_VERSION ?= 0.8.5
OMLX_WHEEL   := omlx-$(OMLX_VERSION)-cp313-cp313-macosx_15_0_universal2.whl
OMLX_SHA256  ?= 435da683ba7d7ddefff139042b8efa8a1595be99dd5788527833b7f2010c8859
PLIST        := $(LLM_HOME)/launchd/com.local-llm.omlx.plist
PY           := $(LLM_HOME)/runtime/uv-tools/omlx/bin/python
# The active model's profile (models/*.toml): $(call model,id), $(call model,download.repo)...
model         = $(shell scripts/model-run.sh --get $(1))

# uv/HF isolated inside LLM_HOME (nothing in ~/.local/share/uv or ~/.cache/huggingface)
export LLM_HOME
export UV_TOOL_DIR           := $(LLM_HOME)/runtime/uv-tools
export UV_TOOL_BIN_DIR       := $(LLM_HOME)/bin
export UV_PYTHON_INSTALL_DIR := $(LLM_HOME)/runtime/python
export UV_CACHE_DIR          := $(LLM_HOME)/runtime/uv-cache
export HF_HOME               := $(LLM_HOME)/runtime/hf
export HF_HUB_DISABLE_TELEMETRY := 1

.PHONY: help
help: ## list targets
	@grep -E '^[a-z0-9-]+:.*## ' $(MAKEFILE_LIST) | awk -F':.*## ' '{printf "  %-18s %s\n", $$1, $$2}'

# ---------- on/off (nothing starts on login) ----------
.PHONY: on off status warmup cli
on: ## start the active model's server and load the model
	@if [ "$(call model,server)" = omlx ]; then $(MAKE) -s omlx-start warmup; \
	  else echo "  $(call model,label): served at $(call model,base_url), nothing to start"; fi

warmup: ## load the model
	@for i in $$(seq 60); do curl -sf -o /dev/null http://127.0.0.1:8000/health && break; sleep 1; done; \
	  curl -sf -o /dev/null http://127.0.0.1:8000/health || { echo "  oMLX did not respond; see make omlx-logs"; exit 1; }
	@$(MAKE) -s omlx-load | grep -q '"status":"ok"' && echo "  ready: model loaded" || { echo "  model failed to load; see make omlx-logs"; exit 1; }

off: omlx-stop ## stop the server and free the memory

status: omlx-status ## state of oMLX and the model

cli: ## install the `kleber` command (on/off/model/gate/... from any folder) in ~/.local-llm/bin
	@mkdir -p $(LLM_HOME)/bin
	@sed "s|__REPO__|$(CURDIR)|g" scripts/kleber > $(LLM_HOME)/bin/kleber && chmod 755 $(LLM_HOME)/bin/kleber
	@echo "  installed $(LLM_HOME)/bin/kleber (rerun after moving the repo)"
	@case ":$$PATH:" in *":$(LLM_HOME)/bin:"*) ;; *) echo '  add to ~/.zshrc: export PATH="$$PATH:$$HOME/.local-llm/bin"';; esac

# ---------- oMLX + model (native, no Homebrew) ----------
.PHONY: omlx-install model-pull omlx-service omlx-start omlx-stop omlx-unload omlx-load omlx-kill omlx-logs omlx-status bench omlx-uninstall
omlx-install: ## install oMLX (pinned official wheel + sha256) in an isolated uv venv
	@mkdir -p $(LLM_HOME)/runtime/dl && chmod 700 $(LLM_HOME)
	gh release download v$(OMLX_VERSION) -R jundot/omlx -p '$(OMLX_WHEEL)' -D $(LLM_HOME)/runtime/dl --clobber
	echo "$(OMLX_SHA256)  $(LLM_HOME)/runtime/dl/$(OMLX_WHEEL)" | shasum -a 256 -c
	uv tool install --force --python 3.13 --managed-python "$(LLM_HOME)/runtime/dl/$(OMLX_WHEEL)[grammar]"   # grammar: xgrammar, needed by the Qwen4 tokenizer
	uv cache clean
	@test -s $(LLM_HOME)/omlx.key || (umask 077; openssl rand -hex 32 > $(LLM_HOME)/omlx.key)

model-pull: ## download the active model (pinned revision) to ~/.local-llm/omlx/models
	@test -n "$(call model,download.repo)" || { echo "  the active model's profile has no [download]"; exit 1; }
	uvx --from huggingface_hub hf download $(call model,download.repo) --revision $(call model,download.revision) --local-dir $(LLM_HOME)/omlx/models/$(call model,id)

omlx-service: ## install the launchd job in ~/.local-llm/launchd (outside LaunchAgents: no start on login)
	@mkdir -p $(LLM_HOME)/bin $(LLM_HOME)/logs $(LLM_HOME)/launchd
	install -m 755 scripts/omlx-run.sh $(LLM_HOME)/bin/omlx-run
	sed "s|__LLM_HOME__|$(LLM_HOME)|g" deploy/mac/com.local-llm.omlx.plist > $(PLIST)

omlx-start: ## start the oMLX server (the model loads on the first request)
	@for i in 1 2 3 4 5; do \
	  launchctl print gui/$$(id -u)/com.local-llm.omlx >/dev/null 2>&1 && exit 0; \
	  launchctl bootstrap gui/$$(id -u) $(PLIST) 2>/dev/null && exit 0; sleep 2; \
	done; echo "  could not start oMLX"; exit 1

omlx-stop: ## stop the server and free all memory
	@launchctl bootout gui/$$(id -u)/com.local-llm.omlx 2>/dev/null || true
	@for i in $$(seq 15); do launchctl print gui/$$(id -u)/com.local-llm.omlx >/dev/null 2>&1 || exit 0; sleep 1; done

omlx-unload: ## unload the model, server stays up (~16 GB -> ~1 GB)
	@curl -s -X POST -H "Authorization: Bearer $$(cat $(LLM_HOME)/omlx.key)" http://127.0.0.1:8000/v1/models/$(call model,id)/unload; echo

omlx-load: ## preload the model (skips the wait on the first request)
	@curl -s -X POST -H "Authorization: Bearer $$(cat $(LLM_HOME)/omlx.key)" http://127.0.0.1:8000/v1/models/$(call model,id)/load; echo

omlx-kill: ## emergency: kill the process now (launchd restarts the server, without the model)
	-pkill -KILL -x omlx-server

omlx-logs: ## follow the oMLX log
	tail -f $(LLM_HOME)/logs/omlx.log

omlx-status: ## server up? model loaded? memory
	@launchctl print gui/$$(id -u)/com.local-llm.omlx 2>/dev/null | grep -m2 -E '^[[:space:]]+(state|pid) =' || echo "  server stopped"
	@$(PY) -I scripts/omlx_status.py

bench: ## benchmark of the active model (TTFT, tok/s, tools, vision) -> JSON on stdout
	OMLX_MODEL=$(call model,id) $(PY) -I scripts/bench_omlx.py $(ARGS)

omlx-uninstall: ## remove the oMLX service and runtime (models stay in ~/.local-llm/omlx/models)
	-launchctl bootout gui/$$(id -u)/com.local-llm.omlx
	-rm -f $(PLIST) $(LLM_HOME)/bin/omlx-run
	-rm -f $(HOME)/Library/LaunchAgents/com.local-llm.omlx.plist   # old location (before manual on/off)
	-uv tool uninstall omlx
	-rm -rf $(HOME)/.omlx   # shim that oMLX creates by itself

# ---------- Coding worker (ADR 0005): Pi pointed at the active model ----------
PI_VERSION       ?= 1.7.0
CODING           := $(LLM_HOME)/coding
NPM_LOCAL        := npm_config_cache=$(LLM_HOME)/runtime/npm-cache npm install --ignore-scripts --no-fund --no-audit --save-exact

.PHONY: coding-install pi-install
coding-install: pi-install ## install the coding worker (ADR 0005)

pi-install: ## Pi (pinned) in ~/.local-llm/coding/pi -> ~/.local-llm/bin/kleber-pi
	@mkdir -p $(CODING)/pi/agent $(LLM_HOME)/bin
	$(NPM_LOCAL) --prefix $(CODING)/pi @earendil-works/pi-coding-agent@$(PI_VERSION)
	sed "s|__LLM_HOME__|$(LLM_HOME)|g" scripts/pi-run.sh > $(LLM_HOME)/bin/kleber-pi && chmod 755 $(LLM_HOME)/bin/kleber-pi
	@scripts/model-run.sh $$(scripts/model-run.sh --active)   # writes Pi's configuration

# ---------- Quality gate (ADR 0007) ----------
GITLEAKS_VERSION := 8.30.1
GITLEAKS_ARCHIVE := gitleaks_$(GITLEAKS_VERSION)_darwin_arm64.tar.gz
GITLEAKS_SHA256  := b40ab0ae55c505963e365f271a8d3846efbc170aa17f2607f13df610a9aeb6a5

.PHONY: gate-install gate-test gate-prove
gate-install: ## install the gate's one binary, gitleaks (pinned + sha256), in ~/.local-llm/gate/bin
	@mkdir -p $(LLM_HOME)/runtime/dl $(LLM_HOME)/gate/bin
	curl -fsSL -o $(LLM_HOME)/runtime/dl/$(GITLEAKS_ARCHIVE) https://github.com/gitleaks/gitleaks/releases/download/v$(GITLEAKS_VERSION)/$(GITLEAKS_ARCHIVE)
	echo "$(GITLEAKS_SHA256)  $(LLM_HOME)/runtime/dl/$(GITLEAKS_ARCHIVE)" | shasum -a 256 -c
	tar -xzf $(LLM_HOME)/runtime/dl/$(GITLEAKS_ARCHIVE) -C $(LLM_HOME)/gate/bin gitleaks

gate-test: ## lint, types and tests of the gate, the report and the model switch
	uvx ruff@0.14.10 format --config gate/ruff.toml --check gate tests/gate evals scripts/model.py
	uvx ruff@0.14.10 check --config gate/ruff.toml gate tests/gate evals scripts/model.py
	cd gate && uvx --python 3.13 mypy@1.19.1 --strict --cache-dir=/dev/null *.py ../scripts/model.py
	uv run --no-project --managed-python --python 3.13 python -m unittest discover -s tests/gate

gate-prove: ## plant known defects in throwaway clones of Lagom; every one must be caught (~3 min)
	uv run --no-project --managed-python --python 3.13 python tests/gate/prove_lagom.py $(or $(LAGOM),$(HOME)/Git/lagom)

# ---------- Coding tasks: local worker against a paid model (evals/) ----------
BAB_COMMIT := 5fac741
EVAL_PY    := uv run --no-project --managed-python --python 3.13 python evals/run.py

.PHONY: evals-fetch evals-validate evals
evals-fetch: ## download the 12 bug-fix tasks of Big Agentic Brain (Apache-2.0, pinned commit)
	@test -d $(CODING)/evals/bab/.git || git clone -q https://github.com/enhesa/big-agentic-brain.git $(CODING)/evals/bab
	git -C $(CODING)/evals/bab checkout -q --detach $(BAB_COMMIT)

evals-validate: ## no model: every task fails as shipped and passes when solved
	$(EVAL_PY) --validate $(ARGS)

evals: ## run the tasks: make evals ARGS="--worker local" (sonnet spends the subscription)
	$(EVAL_PY) $(ARGS)

# ---------- Operations ----------
.PHONY: stats nuke
stats: ## memory of oMLX and the system
	-@p=$$(pgrep -x omlx-server) && footprint -p $$p | head -2 | tail -1
	@sysctl -n vm.swapusage; memory_pressure | tail -1

nuke: ## remove EVERYTHING, including models and data (asks for confirmation first)
	@read -p "Delete all of $(LLM_HOME) (models, memory, secrets)? [type DELETE] " a; \
	  if [ "$$a" = DELETE ]; then \
	    $(MAKE) -s omlx-uninstall &&rm -rf $(LLM_HOME) && echo removed; \
	  else echo cancelled; fi
