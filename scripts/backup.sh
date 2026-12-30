#!/usr/bin/env bash
# Full, stopped-server backup. Restarts only a server that was running beforehand.
# Do not start another writer against this volume while this script runs.
set -euo pipefail
umask 077
ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
DC="$ROOT/scripts/mc"
backup_dir="${MC_BACKUP_DIR:-${XDG_STATE_HOME:-$HOME/.local/state}/minecraft-fabric-server/backups}"
mkdir -p -- "$backup_dir"
# mkdir is an atomic local lock. A stale lock after SIGKILL requires inspection.
lock_dir="$backup_dir/.backup.lock"
if ! mkdir -- "$lock_dir" 2>/dev/null; then
  echo "Backup already running, or stale lock: $lock_dir" >&2
  exit 1
fi
restart=0
part=''
cleanup() {
  local status=$?
  trap - EXIT
  if [[ -n "$part" && -f "$part" ]]; then rm -f -- "$part"; fi
  if [[ "$restart" == 1 ]]; then
    echo "Restarting the existing server container..." >&2
    if ! "$DC" start mc >&2; then
      echo "ERROR: restart failed; run docker compose start mc manually." >&2
      status=1
    fi
  fi
  rmdir -- "$lock_dir" || true
  exit "$status"
}
trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM

existing="$("$DC" ps --all --quiet mc)"
if [[ -z "$existing" ]]; then
  echo "No existing mc container. Start the server before taking its first backup." >&2
  exit 1
fi
running="$("$DC" ps --status running --quiet mc)"
if [[ -n "$running" ]]; then
  restart=1
  echo "Stopping Minecraft for a full-data backup (players will disconnect)..." >&2
  "$DC" stop mc >&2
fi
# Refuse to copy while the service is still running.
if [[ -n "$("$DC" ps --status running --quiet mc)" ]]; then
  echo "Server is still running; refusing an inconsistent backup." >&2
  exit 1
fi
stamp="$(date -u +%Y%m%dT%H%M%SZ)"
part="$(mktemp "$backup_dir/minecraft-$stamp.XXXXXX.part")"
# Use the existing container's actual mounts and image, not a potentially edited
# Compose configuration. All mounts are read-only and no ports are published.
image="$(docker inspect --format '{{.Image}}' "$existing")"
docker run --rm --network none --read-only --user 0:0 \
  --volumes-from "$existing:ro" --entrypoint /bin/sh "$image" \
  -c 'tar -C /data -czf - .' > "$part"
tar -tzf "$part" >/dev/null
final="${part%.part}.tar.gz"
mv -- "$part" "$final"
part=''
printf 'Backup: %s\n' "$final"
echo "Copy this archive and the matching repository revision off-host." >&2
