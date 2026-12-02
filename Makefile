# OnePledge layer 1 developer targets (SPEC 2.3). Run from the repository root.

PYTHON ?= python3
PIP_FLAGS ?=
SEED ?= 20261117
PROFILE ?= full
FORCE ?=

# Installable packages, in dependency order: the test tools first, since every package's dev extra
# declares them (SPEC_DECISIONS 117).
PACKAGES := tools contracts/fakes datagen outside_records bank_agent evaluation key_holder registry ledger_verifier
# The exact versions `make ci` last passed with, transitive dependencies included (SPEC_DECISIONS 136).
CONSTRAINTS := $(CURDIR)/constraints.txt
CONSTRAINTS_VENV := var/constraints-venv
# Import name of each package, used for the per package coverage gates.
COVERAGE_PACKAGES := onepledge_contract_fakes onepledge_datagen onepledge_outside_records
# The evaluation gate covers its scorecard, the code that grades the run (SPEC 2.2).
EVALUATION_SCORECARD := */onepledge_evaluation/scorecard/*
# The bank agent gate covers its domain and application layers combined (SPEC 2.2).
BANK_CORE := */onepledge_bank_agent/domain/*,*/onepledge_bank_agent/application/*
COVERAGE_MIN := 85
# The bank agent's unit-only gate (SPEC_DECISIONS 63) keeps its data apart from the full run's.
BANK_UNIT_COVERAGE := COVERAGE_FILE=.coverage.bank-unit
# mypy runs once per package so that test helpers with the same file name do not collide.
MYPY := $(PYTHON) -m mypy --config-file pyproject.toml
TEST_PATHS := $(foreach p,$(PACKAGES),$(p)/tests)
DATA_DIR := var/data/$(PROFILE)-$(SEED)

.DEFAULT_GOAL := help
# The harness reads .env in this directory; FORCE=1 lets `make env` replace it.
EVAL := onepledge-eval
FORCE_FLAG := $(if $(FORCE),--force,)

.PHONY: help setup constraints lint format typecheck contracts-check test test-fast test-sweep ci data clean \
	env db-up migrate db-reset seed up down status demo scorecard

help: ## List the targets with one line each
	@echo "OnePledge layer 1 targets:"
	@awk 'BEGIN {FS = ":.*## "} /^[a-z][a-z-]*:.*## / {printf "  %-16s %s\n", $$1, $$2}' $(MAKEFILE_LIST)

setup: ## Install every package editable with its dev tools, pinned by constraints.txt
	@for p in $(PACKAGES); do \
		echo "setup: installing $$p"; \
		$(PYTHON) -m pip install --quiet $(PIP_FLAGS) -c "$(CONSTRAINTS)" -e "$$p[dev]" || exit 1; \
	done
	@if [ ! -f .env ]; then $(MAKE) --no-print-directory env; fi
	@echo "setup: done"

# A new virtual environment without the constraints, so pip resolves the declared ranges afresh;
# its frozen versions become constraints.txt. Run `make ci` on them before committing the file.
constraints: ## Resolve every dependency afresh in a new environment and rewrite constraints.txt
	@echo "constraints: resolving the declared ranges in $(CONSTRAINTS_VENV)"
	@rm -rf $(CONSTRAINTS_VENV)
	@$(PYTHON) -m venv $(CONSTRAINTS_VENV)
	@for p in $(PACKAGES); do \
		$(CONSTRAINTS_VENV)/bin/python -m pip install --quiet $(PIP_FLAGS) -e "$$p[dev]" || exit 1; \
	done
	@{ \
		echo "# The exact versions of every runtime and dev dependency of layer 1, transitive ones"; \
		echo "# included (SPEC_DECISIONS 136). make setup installs with -c constraints.txt; make"; \
		echo "# constraints rewrites this file, and make ci must pass on it before it is committed."; \
		printf '# Resolved with Python %s on %s.\n' \
			"$$($(CONSTRAINTS_VENV)/bin/python -c 'import platform; print(platform.python_version())')" \
			"$$(uname -s)"; \
		$(CONSTRAINTS_VENV)/bin/python -m pip freeze --exclude-editable; \
	} > "$(CONSTRAINTS).new"
	@mv "$(CONSTRAINTS).new" "$(CONSTRAINTS)"
	@echo "constraints: wrote $$(grep -c '==' "$(CONSTRAINTS)") pins to constraints.txt; run make ci on them"

lint: ## Check lint rules and formatting with ruff
	@echo "lint: ruff check"
	@$(PYTHON) -m ruff check .
	@echo "lint: ruff format --check"
	@$(PYTHON) -m ruff format --check .

format: ## Format the code and apply safe lint fixes
	@echo "format: ruff format"
	@$(PYTHON) -m ruff format .
	@echo "format: ruff check --fix"
	@$(PYTHON) -m ruff check --fix .

typecheck: ## Run mypy in strict mode over every source and test tree
	@echo "typecheck: contracts/fakes"
	@$(MYPY) contracts/fakes/src contracts/fakes/tests
	@echo "typecheck: tools"
	@$(MYPY) tools/src tools/tests
	@echo "typecheck: datagen"
	@$(MYPY) datagen/src datagen/tests
	@echo "typecheck: outside_records"
	@$(MYPY) outside_records/src outside_records/tests outside_records/migrations
	@echo "typecheck: bank_agent"
	@MYPYPATH=outside_records/src:contracts/fakes/src $(MYPY) bank_agent/src bank_agent/tests bank_agent/migrations
	@echo "typecheck: evaluation"
	@$(MYPY) evaluation/src evaluation/tests
	@echo "typecheck: key_holder"
	@MYPYPATH=bank_agent/src $(MYPY) key_holder/src key_holder/tests key_holder/migrations
	@echo "typecheck: registry"
	@$(MYPY) registry/src registry/tests registry/migrations registry/scripts
	@echo "typecheck: ledger_verifier"
	@MYPYPATH=bank_agent/src $(MYPY) ledger_verifier/src ledger_verifier/tests

contracts-check: ## Validate the contracts, their examples and the test vectors
	@echo "contracts-check: onepledge-contracts check"
	@onepledge-contracts check --contracts-dir contracts

# The unit-only gate: `-m unit` (no PostgreSQL, network or child process), at least COVERAGE_MIN% of the
# bank agent's domain and application with branches on. $(1) is the target name used in its lines.
define bank_unit_gate
	@echo "$(1): unit only pytest -m unit for onepledge_bank_agent with coverage"
	@$(BANK_UNIT_COVERAGE) $(PYTHON) -m coverage erase
	@$(BANK_UNIT_COVERAGE) $(PYTHON) -m pytest bank_agent/tests -q -m unit \
		--cov=onepledge_bank_agent --cov-branch --cov-report=
	@echo "$(1): unit only coverage gate for onepledge_bank_agent domain and application (minimum $(COVERAGE_MIN)%)"
	@$(BANK_UNIT_COVERAGE) $(PYTHON) -m coverage report --include="$(BANK_CORE)" --fail-under=$(COVERAGE_MIN) \
		--format=total | awk '{print "$(1): onepledge_bank_agent domain and application unit only coverage " $$0 "%"}'
	@$(BANK_UNIT_COVERAGE) $(PYTHON) -m coverage report --include="$(BANK_CORE)" --fail-under=$(COVERAGE_MIN) \
		> /dev/null || exit 1
endef

test: ## Run every test of every package with its coverage gate, then the bank unit gate
	@echo "test: pytest with coverage"
	@$(PYTHON) -m coverage erase
	@$(PYTHON) -m pytest $(TEST_PATHS) -q $(foreach m,$(COVERAGE_PACKAGES),--cov=$(m)) \
		--cov=onepledge_bank_agent --cov=onepledge_evaluation --cov-branch --cov-report=
	@echo "test: coverage gate for onepledge_bank_agent domain and application (minimum $(COVERAGE_MIN)%)"
	@$(PYTHON) -m coverage report --include="$(BANK_CORE)" --fail-under=$(COVERAGE_MIN) --format=total \
		| awk '{print "test: onepledge_bank_agent domain and application coverage " $$0 "%"}'
	@$(PYTHON) -m coverage report --include="$(BANK_CORE)" --fail-under=$(COVERAGE_MIN) > /dev/null || exit 1
	@for m in $(COVERAGE_PACKAGES); do \
		echo "test: coverage gate for $$m (minimum $(COVERAGE_MIN)%)"; \
		$(PYTHON) -m coverage report --include="*/$$m/*" --fail-under=$(COVERAGE_MIN) --format=total \
			| awk -v m="$$m" '{print "test: " m " coverage " $$0 "%"}'; \
		$(PYTHON) -m coverage report --include="*/$$m/*" --fail-under=$(COVERAGE_MIN) > /dev/null || exit 1; \
	done
	@echo "test: coverage gate for onepledge_evaluation.scorecard (minimum $(COVERAGE_MIN)%)"
	@$(PYTHON) -m coverage report --include="$(EVALUATION_SCORECARD)" --fail-under=$(COVERAGE_MIN) --format=total \
		| awk '{print "test: onepledge_evaluation.scorecard coverage " $$0 "%"}'
	@$(PYTHON) -m coverage report --include="$(EVALUATION_SCORECARD)" --fail-under=$(COVERAGE_MIN) > /dev/null || exit 1
	$(call bank_unit_gate,test)

test-fast: ## Run only the unit and contract tests, then the bank unit coverage gate
	@echo "test-fast: pytest -m 'unit or contract'"
	@$(PYTHON) -m pytest $(TEST_PATHS) -q -m "unit or contract"
	$(call bank_unit_gate,test-fast)

test-sweep: ## Drop every optest_ scratch database and role on the test server, whatever its age
	@$(PYTHON) -m onepledge_testtools.scratch_databases

ci: ## Run lint, typecheck, contracts-check and test, stopping at the first failure
	@$(MAKE) --no-print-directory lint
	@$(MAKE) --no-print-directory typecheck
	@$(MAKE) --no-print-directory contracts-check
	@$(MAKE) --no-print-directory test

data: ## Generate the data set for SEED and PROFILE into var/data (FORCE=1 regenerates)
	@if [ -z "$(FORCE)" ] && [ -f "$(DATA_DIR)/checksums.json" ] \
		&& onepledge-datagen verify --data-dir "$(DATA_DIR)" > /dev/null 2>&1; then \
		echo "data: $(DATA_DIR) already holds a complete data set whose checksums verify; skipping (FORCE=1 regenerates)"; \
	else \
		echo "data: generating profile $(PROFILE) with seed $(SEED) into $(DATA_DIR)"; \
		onepledge-datagen generate --seed "$(SEED)" --profile "$(PROFILE)" --out "$(DATA_DIR)" --force; \
	fi

env: ## Write .env from .env.example with fresh secrets (FORCE=1 replaces it)
	@$(EVAL) env init $(FORCE_FLAG)

db-up: ## Create the four databases and their roles (DOCKER=1 starts postgres first)
	@if [ -n "$(DOCKER)" ]; then \
		echo "db-up: docker compose -f docker-compose.layer1.yml up -d postgres"; \
		docker compose -f docker-compose.layer1.yml up -d postgres || exit 1; \
	fi
	@$(EVAL) db up

migrate: ## Migrate the four databases to head as their owner roles
	@$(EVAL) db migrate

db-reset: ## Drop only this prefix's four databases and roles, then db-up and migrate
	@$(EVAL) db reset

seed: ## Load outside records, reference data and demo users of var/data/PROFILE-SEED
	@$(EVAL) seed --data-dir "$(DATA_DIR)"

up: ## Start the seven services of the local stack, without Docker
	@$(EVAL) stack up

down: ## Stop every service of the local stack
	@$(EVAL) stack down

status: ## One line per service: name, pid, port, up or down
	@$(EVAL) stack status

demo: ## From fresh databases: data, seed, stack, scenes 1-5, 7-9, then the scorecard
	@$(EVAL) demo --seed "$(SEED)" --profile "$(PROFILE)"

scorecard: ## From fresh databases: replay every tape and print the scorecard
	@$(EVAL) scorecard --seed "$(SEED)" --profile "$(PROFILE)"

clean: ## Remove var/, caches and build artefacts (databases are not touched)
	@echo "clean: removing var/, caches and build artefacts"
	@rm -rf var .mypy_cache .ruff_cache .pytest_cache .hypothesis .coverage .coverage.* build dist
	@find . -path ./.git -prune -o \( -name "__pycache__" -o -name "*.egg-info" \) -type d -print \
		| xargs rm -rf
