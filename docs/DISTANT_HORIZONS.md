# Distant Horizons: server rollout and client setup

The server's `mods/base.txt` now includes **distanthorizons:uKIztHql** (official
DH **3.5.0-26.4.1**). The same release is pinned in `client/pack.lock.json`.
No extra container, Voxy bridge or published port is added. Clients without DH
can still join normally; only clients running DH receive its distant views.

Sources: [DH release](https://modrinth.com/mod/distanthorizons/version/uKIztHql),
[project description](https://modrinth.com/mod/distanthorizons),
[server documentation](https://gitlab.com/distant-horizons-team/distant-horizons/-/wikis/1-user-guide/1-frequently-asked-questions/5-server-owners/Server-Owners).

## Upgrade the running server

Arrange downtime; the cold backup stops and restarts the server. Use your
existing checkout, external env file, Compose project name and data source.
Do not switch to a different directory/project and accidentally create a new world.

```sh
export COMPOSE_ENV_FILES="$HOME/.config/minecraft/server.env"
./scripts/backup.sh
git pull --ff-only
docker compose up -d --force-recreate mc
docker compose logs -f mc
```

**The recreate is important:** changing the bind-mounted download manifest alone
does not make `docker compose up` restart an already-running container. A server
restart is required to run the image's mod download/install steps again.

If DH was previously added through `MC_EXTRA_MODRINTH_PROJECTS`, remove that
DH-only entry from the external env file before recreating, preserving any
other extras such as C2ME. Do not leave a conflicting DH version in that setting
or a manually installed second DH JAR in `/data/mods`.

Keep the current Minecraft version, heap, port, whitelist, and world storage.
This update does not change Compose defaults or the host's external env file.
The server's `mods/` directory in Git stores manifests, not live JARs.

## Verify streaming

Import the matching [client pack](../client/README.md), launch it and join.
Confirm DH 3.5.0 loaded on both ends. In DH settings, **Distant Generation** must
be enabled on both sides. Allow time for data preparation and transfer; a large
view is not necessarily populated immediately. Check server logs for exceptions
and the client for visible LODs beyond ordinary view distance.

Server DH settings and data are generated under persistent `/data`, not in this
repository. Use `/dh config` and its in-game tab completion to inspect the exact
options supplied by this version. Do not paste guessed keys from old example
TOML files. This update does not overwrite your generated settings, schedule
pre-generation, or force a large terrain-generation workload.

Start with 128 chunks of client DH distance and conservative CPU settings. Leave
normal server view distance 10 and simulation distance 6. The earlier 4 GiB heap /
6 GiB container recommendation remains a starting point, not a guarantee during
generation. Watch CPU, memory, disk capacity and upload traffic under actual use.

## Pre-generation and disk usage

Do not launch large Chunky and DH generation jobs simultaneously on a small
host. DH LOD storage is separate from normal region files: Chunky completion
alone does not prove that DH's database is ready. Use DH's own documented
pre-generation/import facilities and check progress, initially outside playtime.
DH 3.5 also supports serving saved LODs without generating new terrain on request;
consider that mode after an area has been prepared.

Retain a full stopped-server backup of `/data`, including mod databases. The
existing backup script captures that whole directory. Copy backups off-host.
Keep LOD databases and runtime files out of Git; they can grow substantially.

## Rollback and limitations

For a bad client update, return to the previous Prism instance. For a server
failure, stop the service and restore the pre-change full-data backup with the
matching repository revision using the existing operations guide. Never run two
server processes against one data volume. Do not delete the Docker volume to
troubleshoot a mod problem.

Automated checks validate packaging and published compatibility, not gameplay.
A matching-version client launch/join/LOD-streaming test is still required on the
actual server and players' graphics hardware. Mod Menu is an official beta;
all other mods in this initial client pack are release builds.
