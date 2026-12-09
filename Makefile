.PHONY: install run test fixture-db test-fixture build-site serve-static parse clean \
	docker-build docker-up docker-down docker-run docker-test docker-shell

# Local (no Docker required) -------------------------------------------------
install:
	./scripts/install.sh

run:
	./scripts/run.sh

test:
	./scripts/tests.sh

fixture-db:
	python3 tests/make_fixture_db.py --out data/explorer.db

test-fixture:
	python3 tests/make_fixture_db.py --out data/explorer.db && C3PA_DB_PATH=data/explorer.db PYTHON=python3 ./scripts/tests.sh

build-site:
	python3 tools/build_site.py

serve-static:
	python3 tools/serve.py --port 8011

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
