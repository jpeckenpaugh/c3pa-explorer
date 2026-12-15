#!/usr/bin/env bash
set -e

cd "$(dirname "${BASH_SOURCE[0]}")/.."

FIXTURE_MODE=0
if [ "${C3PA_FIXTURE:-}" = "1" ] || [ "${C3PA_FIXTURE:-}" = "true" ]; then
    FIXTURE_MODE=1
fi

for arg in "$@"; do
    case "$arg" in
        --fixture) FIXTURE_MODE=1 ;;
        --full) FIXTURE_MODE=0 ;;
        -h|--help)
            cat <<'EOF'
Usage: ./scripts/install.sh [--fixture|--full]

  --full     (default) install locked deps, init submodules, and build the
             full 400-document SQLite database via backend.ingest.
  --fixture  install locked deps and build only the deterministic fixture DB
             (from the canonical snapshot) without cloning the dataset or
             running the 400-document rebuild. Also enabled by C3PA_FIXTURE=1.

Environment overrides (env > tests/fixture-profile.json > default):
  PYTHON                  interpreter used to create .venv
  C3PA_DB_PATH            database path to build
  C3PA_FIXTURE_PROFILE    fixture profile JSON path
  C3PA_FIXTURE_ARCHIVE    snapshot archive used for the fixture
  C3PA_FIXTURE_DOCS_PER_SUBSET  documents kept per subset in the fixture
EOF
            exit 0
            ;;
        *)
            echo "Error: unknown argument: $arg (try --help)"
            exit 1
            ;;
    esac
done

echo "=== Installing C3PA Explorer ==="

PYTHON_BIN=""
if [ -n "${PYTHON:-}" ]; then
    PYTHON_BIN="$PYTHON"
elif command -v python3.12 >/dev/null 2>&1; then
    PYTHON_BIN="python3.12"
elif command -v python3 >/dev/null 2>&1; then
    PYTHON_BIN="python3"
else
    echo "Error: Python 3.10+ is required but not installed."
    exit 1
fi

if ! command -v "$PYTHON_BIN" >/dev/null 2>&1; then
    echo "Error: PYTHON=$PYTHON_BIN is not executable."
    exit 1
fi

if ! "$PYTHON_BIN" -c 'import sys; raise SystemExit(0 if sys.version_info >= (3, 10) else 1)'; then
    echo "Error: Python 3.10+ is required (found: $("$PYTHON_BIN" --version 2>&1))."
    exit 1
fi

echo "Using Python binary: $PYTHON_BIN ($($PYTHON_BIN --version))"

if [ ! -d ".venv" ]; then
    echo "Creating virtual environment in .venv..."
    "$PYTHON_BIN" -m venv .venv
fi

LOCKFILE="requirements.lock"
if [ ! -f "$LOCKFILE" ]; then
    echo "Error: $LOCKFILE not found (expected a fully pinned lockfile with hashes)."
    exit 1
fi

echo "Installing/updating locked dependencies from $LOCKFILE..."
.venv/bin/pip install --quiet --disable-pip-version-check --upgrade pip
.venv/bin/pip install --quiet --disable-pip-version-check --require-hashes -r "$LOCKFILE"

DB_PATH="$(.venv/bin/python scripts/fixture_profile.py --get db_path)"

if [ "$FIXTURE_MODE" = "1" ]; then
    echo "Building deterministic fixture database from the canonical snapshot (no 400-document rebuild)..."
    .venv/bin/python tests/make_fixture_db.py
    echo ""
    echo "=== Fixture installation complete! ==="
    echo "Fixture DB:      $DB_PATH"
    echo "Run test suite:  ./scripts/tests.sh"
    echo "Start server:    ./scripts/run.sh"
    exit 0
fi

if [ -d ".git" ]; then
    echo "Initializing git submodules..."
    git submodule update --init --recursive || true
fi

echo "Building SQLite database (re-extracting & aligning dataset)..."
.venv/bin/python -m backend.ingest --db "$DB_PATH"

echo ""
echo "=== Installation complete! ==="
echo "Database:        $DB_PATH"
echo "Run test suite:  ./scripts/tests.sh"
echo "Start server:    ./scripts/run.sh"
