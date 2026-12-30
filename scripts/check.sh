#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
cd -- "$ROOT"
for script in scripts/mc scripts/*.sh; do bash -n "$script"; done
python3 -m unittest discover -s tests -v
if command -v docker >/dev/null 2>&1 && docker compose version >/dev/null 2>&1; then
  docker compose config --quiet
else
  echo "NOTE: Docker Compose validation skipped; Docker Compose is not installed." >&2
fi
