#!/usr/bin/env bash
set -e

cd "$(dirname "${BASH_SOURCE[0]}")/.."

if [ ! -d ".venv" ]; then
    echo "Error: .venv not found. Run ./scripts/install.sh (or ./scripts/install.sh --fixture) first."
    exit 1
fi

exec .venv/bin/python -m backend.ingest "$@"