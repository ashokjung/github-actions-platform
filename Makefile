# Local CI for the platform: validate and test everything before you push.
#
#   make help        list the targets
#   make setup       one-time: Python venv with every linter and test tool
#   make check       fast pre-push gate (static checks + unit tests, ~1 min)
#   make all         everything CI runs that can run locally
#
# Examples/samples are built with the inputs from .github/workflows/self-test.yml
# (see scripts/local_ci.py), so local results match CI.

SHELL         := bash
.SHELLFLAGS   := -eu -o pipefail -c
.DEFAULT_GOAL := help

VENV   ?= .platformvenv
PYTHON ?= $(VENV)/bin/python
export PATH := $(CURDIR)/$(VENV)/bin:$(PATH)

# Pinned like validate-platform.yml
YAMLLINT_VERSION := 1.38.0
ZIZMOR_VERSION   := 1.33.1

LOCAL_CI = $(PYTHON) scripts/local_ci.py
# Extra flags for local_ci.py, e.g. make projects ARGS="--skip-e2e --allow-missing"
ARGS ?=

.PHONY: help setup doctor list validate check unit projects project images security all pre-push install-hook uninstall-hook clean

help: ## Show this help
	@echo "Usage: make <target> [ARGS=...]"
	@echo
	@grep -E '^[a-zA-Z_-]+:.*## ' $(MAKEFILE_LIST) | awk -F':.*## ' '{printf "  \033[36m%-15s\033[0m %s\n", $$1, $$2}'
	@echo
	@echo "Examples:"
	@echo "  make check                         before every push"
	@echo "  make project JOB=sample-java       one example/sample (names: make list)"
	@echo "  make projects ARGS=--skip-e2e      all examples without Playwright"
	@echo "  make all ARGS=--allow-missing      everything; skip jobs whose tools are missing"

$(PYTHON):
	python3 -m venv $(VENV)

setup: $(PYTHON) ## One-time setup: venv with pytest, PyYAML, yamllint, zizmor, shellcheck, actionlint
	$(PYTHON) -m pip install -q --upgrade pip
	$(PYTHON) -m pip install -q -r tests/requirements.txt yamllint==$(YAMLLINT_VERSION) zizmor==$(ZIZMOR_VERSION) shellcheck-py
	$(PYTHON) scripts/local_ci.py install-actionlint
	@echo; echo "Setup done. Run 'make doctor' to see which optional toolchains are available."

doctor: ## Show which tools are installed for each target
	@$(LOCAL_CI) doctor

list: ## List the example/sample jobs from self-test.yml
	@$(LOCAL_CI) list

validate: ## Static checks + unit tests (same as validate-platform.yml)
	bash scripts/validate-workflows.sh

check: validate ## Fast pre-push gate (alias of validate)

unit: ## Unit, contract and shell-script tests only
	$(PYTHON) -m pytest -q tests/unit

projects: ## Build + test every example and sample like self-test.yml
	$(LOCAL_CI) projects $(ARGS)

project: ## One example/sample: make project JOB=<name>
	@test -n "$(JOB)" || { echo "Usage: make project JOB=<name>   (names: make list)"; exit 2; }
	$(LOCAL_CI) projects --only $(JOB) $(ARGS)

images: ## Build the self-test Docker images and gate them with Trivy
	$(LOCAL_CI) images $(ARGS)

security: ## Gitleaks + Semgrep + Trivy fs over the repo (platform-security.yml)
	$(LOCAL_CI) security $(ARGS)

all: validate security projects images ## Everything that can run locally
	@echo; echo "All local checks passed. (CodeQL and dependency review run on GitHub only.)"

pre-push: all ## Alias of all

install-hook: ## Git pre-push hook running 'make check' (HOOK_TARGET=all for everything)
	@printf '#!/usr/bin/env bash\n# Installed by make install-hook. Skip once with: git push --no-verify\nexec make -C "$$(git rev-parse --show-toplevel)" %s\n' "$(or $(HOOK_TARGET),check)" > .git/hooks/pre-push
	@chmod +x .git/hooks/pre-push
	@echo "pre-push hook installed: runs 'make $(or $(HOOK_TARGET),check)' before every push."

uninstall-hook: ## Remove the git pre-push hook
	@rm -f .git/hooks/pre-push
	@echo "pre-push hook removed."

# Only generated output: never node_modules, virtualenvs or source.
CLEAN_PATHS := .local-ci \
  samples/java-service/build-artifact samples/java-service/target \
  examples/java-springboot/target examples/java-gradle/build \
  examples/python-fastapi/reports samples/python-service/reports \
  examples/nodejs-api/coverage samples/node-service/coverage \
  examples/react-app/coverage examples/react-app/dist \
  examples/react-app/playwright-report examples/react-app/test-results

clean: ## Remove local CI output and example build output
	rm -rf $(CLEAN_PATHS)
