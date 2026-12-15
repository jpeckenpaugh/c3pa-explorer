.PHONY: install install-fixture run test fixture-db test-fixture build-site serve-static parse clean \
	docker-build docker-up docker-down docker-run docker-test docker-shell

# Interpreter selection: env/CLI PYTHON > repo .venv > python3.12 > python3.
# Override with `make test-fixture PYTHON=/path/to/python` if needed.
PYTHON ?= $(shell if [ -x .venv/bin/python ]; then echo .venv/bin/python; elif command -v python3.12 >/dev/null 2>&1; then echo python3.12; else echo python3; fi)

# Local (no Docker required) -------------------------------------------------
install:
	./scripts/install.sh

install-fixture:
	./scripts/install.sh --fixture

run:
	./scripts/run.sh

test:
	PYTHON="$(PYTHON)" ./scripts/tests.sh

# Fixture DB path, archive and docs-per-subset come from the checked-in
# fixture profile (tests/fixture-profile.json); env C3PA_DB_PATH,
# C3PA_FIXTURE_ARCHIVE, C3PA_FIXTURE_DOCS_PER_SUBSET override it.
fixture-db:
	"$(PYTHON)" tests/make_fixture_db.py

test-fixture:
	"$(PYTHON)" tests/make_fixture_db.py
	PYTHON="$(PYTHON)" ./scripts/tests.sh

build-site:
	"$(PYTHON)" tools/build_site.py

serve-static:
	"$(PYTHON)" tools/serve.py --port 8011

# Pass through script args, e.g.:
#   make parse ARGS="--source /path/to/c3pa-llm-policies-dataset --db data/explorer.db"
parse:
	./scripts/parse.sh $(ARGS)

clean:
	rm -rf site tests/expected
	find . -type d -name '__pycache__' -prune -exec rm -rf {} +
	find . -type f -name '*.pyc' -delete

# Docker wrappers (existing local scripts remain the source of truth) --------
docker-build:
	docker compose -f docker/docker-compose.yml build

docker-up:
	docker compose -f docker/docker-compose.yml up --build

docker-down:
	docker compose -f docker/docker-compose.yml down

docker-run:
	docker compose -f docker/docker-compose.yml run --rm --service-ports app

docker-test:
	docker compose -f docker/docker-compose.yml --profile test run --rm test

docker-shell:
	docker compose -f docker/docker-compose.yml run --rm --entrypoint sh app
