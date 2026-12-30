# Operations

Run commands from the checkout with the **same** `COMPOSE_ENV_FILES`, exported
settings, and project name used to start the server. These instructions use
Bash on a Linux host. Do not `source` untrusted env files: let Compose parse them.

## First start and access

Review the Minecraft EULA, configure your whitelist, and verify the resolved
configuration locally:

```sh
export COMPOSE_ENV_FILES="$HOME/.config/minecraft/server.env"
docker compose config --quiet
docker compose up -d
docker compose ps
docker compose logs --tail=150 mc
docker compose exec -T mc rcon-cli list
```

Inspect startup logs for successful Fabric/mod loading. Join with a matching
26.4.1 Java client and confirm world saves survive a graceful restart. Do not
claim this stack works on your host until those checks pass.

A Docker health check marks health; `restart: unless-stopped` does not by itself
restart a running-but-unhealthy container. Allow time for initial downloads and
world generation. Investigate unhealthy status before adding aggressive restarts.

Only the configured Minecraft TCP port is published. Configure the host/network
firewall and router forwarding deliberately. Binding to `127.0.0.1` makes the
service host-local. Docker port publishing and firewall behavior must be checked
on the actual host. Keep online authentication enabled. Access to the Docker
socket or Docker group is privileged; do not grant it to untrusted players.

Keep RCON private. Use `docker compose exec mc rcon-cli` for administration.
Do not paste `docker compose config`, server properties, or log files into public
issues without checking for credentials and personal information.

## Administration

```sh
docker compose exec -T mc rcon-cli whitelist add PLAYER
docker compose exec -T mc rcon-cli whitelist remove PLAYER
docker compose exec -T mc rcon-cli op PLAYER
docker compose exec -T mc rcon-cli deop PLAYER
```

Remove revoked usernames from `MC_WHITELIST` or `MC_OPS` as well, otherwise the
next startup can re-add them. No operator is configured by default.

Chunky is installed but does not automatically start pre-generation. Use its
in-game/console help to select a world, center and radius, then start a bounded
job when players are not active. Monitor disk space and avoid an unbounded job.
spark is installed for on-demand profiling; inspect what a profile contains
before sharing its viewer link publicly.

## Cold backup

```sh
export MC_BACKUP_DIR=/srv/backups/minecraft
./scripts/backup.sh
```

The script acquires a local lock, stops the existing server if running, uses
its actual image and mounts with read-only access to archive all of `/data`,
checks the archive can be read, then restarts the existing container. The archive
includes worlds, configuration, player data, and any persisted mod databases.
Keep the matching Git revision and machine config in your backup inventory.

A trap attempts restart after failures/signals. SIGKILL, host failure, or Docker
failure can still leave the server stopped or a stale lock. Inspect state before
removing a stale `.backup.lock`; never remove another active backup's lock.
Backup integrity validation is not a restore test. No retention/deletion policy
is applied automatically, and no data leaves this host automatically.

Do not start/recreate the service from another process during a backup. There is
no distributed lock across machines. Allocate enough disk space for the archive
and copy it off-host through your existing backup system.

## Restore without overwriting the live world

Use a trusted backup and a new, empty absolute host directory. Extract as root
only when needed to preserve the stored ownership; the archive contains private
server configuration. Never extract an untrusted archive as root.

```sh
sudo install -d -m 750 /srv/minecraft/restore-test
sudo tar -xzf /srv/backups/minecraft/SELECTED-BACKUP.tar.gz \
  -C /srv/minecraft/restore-test
```

Ensure the configured UID/GID can read/write the restored data. Choose the
matching repository revision and a separate project, host-local port, and data
source, leaving the live server untouched:

```sh
COMPOSE_PROJECT_NAME=minecraft-restore-test \
MC_BIND_ADDRESS=127.0.0.1 MC_PORT=25567 \
MC_DATA_SOURCE=/srv/minecraft/restore-test \
docker compose up -d
```

Repeat these overrides (or save them in a separate external env file) for every
command addressing the restore test. Verify logs, join through an appropriate
local connection/tunnel, and check expected world state. Only after verification
plan a live cutover. Do not run two processes against the same data source.

## Upgrades and rollback

1. Record the Git revision, effective external config, image digest, and active mods.
2. Make and copy off-host a stopped-server backup.
3. Update the Minecraft/Fabric/mod pins together on a branch and run validation.
4. Test the new combination using a **copy** of the world and a different project,
   port, and storage path. Include a real client join and save/restart test.
5. During a maintenance window, use `docker compose up -d` for the live deployment.

Do not point an older Minecraft version at a world already upgraded by a newer
version. Rollback means restoring the matching data backup **and** configuration
and image, not merely reverting the Compose file. Updates to the Java image can
also change behavior; the default `java25` tag is mutable. To pin after testing:

```dotenv
MC_IMAGE=itzg/minecraft-server:java25@sha256:YOUR_VERIFIED_IMAGE_DIGEST
```

Do not paste that placeholder literally. Obtain the actual image digest from the
registry or `docker image inspect` after pulling the intended image.

## Multiple independent servers

Give each server a separate external env file with distinct `COMPOSE_PROJECT_NAME`
and `MC_PORT`, and do not reuse a bind-mounted data directory. Project-scoped
named volumes are separate automatically. A changed project name looks like a
new empty world unless data is explicitly migrated; it does not erase the old
volume. Never use `docker compose down -v` as routine cleanup on a live server.
