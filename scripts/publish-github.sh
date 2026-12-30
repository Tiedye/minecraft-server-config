#!/usr/bin/env bash
# Publishes only an explicit allowlist of repository resources, never live data.
set -euo pipefail
ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
repo="${1:-minecraft-fabric-server}"
if [[ $# -gt 1 || ! "$repo" =~ ^[A-Za-z0-9][A-Za-z0-9._-]*$ ]]; then
  echo "Usage: $0 [repository-name] (creates a PRIVATE repo in the authenticated personal account)" >&2
  exit 2
fi
for cmd in git gh; do
  command -v "$cmd" >/dev/null 2>&1 || { echo "Missing command: $cmd" >&2; exit 127; }
done
gh auth status >/dev/null 2>&1 || { echo "Authenticate first: gh auth login" >&2; exit 1; }
login="$(gh api user --jq .login)"
id="$(gh api user --jq .id)"
cd -- "$ROOT"
parent="$(git rev-parse --show-toplevel 2>/dev/null || true)"
if [[ -n "$parent" && "$parent" != "$ROOT" ]]; then
  echo "Refusing to initialize inside another Git repository: $parent" >&2
  exit 1
fi
if [[ ! -e .git ]]; then git init -b main; fi
if git remote get-url origin >/dev/null 2>&1; then
  echo "An origin remote already exists; use git push instead." >&2
  exit 1
fi
if git rev-parse --verify HEAD >/dev/null 2>&1; then
  echo "This helper is for initial publication only; inspect existing commits and publish with gh repo create." >&2
  exit 1
fi
if ! git diff --cached --quiet; then
  echo "There are staged files. Inspect/unstage them before initial publication." >&2
  exit 1
fi
# Use existing Git identity where available; otherwise the authenticated account's
# GitHub noreply address. Identity settings are local to this repository.
if ! git config user.name >/dev/null; then git config --local user.name "$login"; fi
if ! git config user.email >/dev/null; then git config --local user.email "${id}+${login}@users.noreply.github.com"; fi
git add -- .gitignore .gitattributes .env.example compose.yaml README.md \
  versions.lock.json mods/base.txt mods/c2me.txt \
  scripts/mc scripts/backup.sh scripts/publish-github.sh scripts/verify-versions.py \
  scripts/check.sh tests/test_repository.py tests/test_compose.py \
  docs/OPERATIONS.md docs/VALIDATION.md .github/workflows/validate.yml \
  docs/DISTANT_HORIZONS.md client/README.md client/RELEASE-NOTES.md \
  client/pack.lock.json client/build.py client/overrides/CLIENT-README.txt \
  client/overrides/config/modmenu.json tests/test_client_pack.py \
  .github/workflows/client-pack.yml
# Preserve execute bits even when extracted on a filesystem that dropped them.
git update-index --chmod=+x scripts/mc scripts/backup.sh scripts/publish-github.sh \
  scripts/verify-versions.py scripts/check.sh
git commit -m "Add pinned Fabric 26.4.1 server with configurable Docker Compose deployment"
gh repo create "$login/$repo" --private --source "$ROOT" --remote origin --push \
  --description "Fabric 26.4.1 Minecraft server: Docker Compose, pinned performance mods, host-local configuration"
