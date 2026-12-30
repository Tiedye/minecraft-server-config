# Minecraft server configuration

A single persistent Minecraft Java Edition **26.4.1** server using Docker Compose
and `itzg/minecraft-server:java25`. No custom image build or manual JAR download
is required. The game, Fabric launcher/loader, and selected mods are pinned.
The image tag is mutable; set `MC_IMAGE` to a verified digest to pin it too.

**Starting this configuration accepts the [Minecraft EULA](https://www.minecraft.net/eula)
by default (`MC_EULA=TRUE`). Read and accept it before running the server. Set
`MC_EULA=FALSE` to prevent startup instead.**

## Distant Horizons and the Prism client pack

Distant Horizons **3.5.0-26.4.1** is now part of the server's pinned base mods.
The [client folder](client/README.md) contains the matching client pack,
Prism installation instructions and a reproducible `.mrpack` builder. Download
[client-v1.0.0](https://github.com/Tiedye/minecraft-server-config/releases/tag/client-v1.0.0)
from GitHub Releases and import its mrpack in Prism. The server owner has
confirmed successful Prism launch, server join and DH streaming with this
configuration deployed. See the [validation record](docs/VALIDATION.md) for
scope; the original pack and its pinned versions are unchanged.

**Already running this server?** Follow the [DH rollout guide](docs/DISTANT_HORIZONS.md)
when adding DH for the first time: back up before pulling, then use
`docker compose up -d --force-recreate mc`. A changed mod manifest alone does
not restart an existing container. All host-local settings and persistent
storage remain unchanged. The later validation/release-status update alone
requires no server restart or client reinstall.

## Start

Requires Docker Engine with a modern Docker Compose plugin. Bash is needed only
for the helper scripts; Python 3.10+ is needed only for validation.

Clone the public configuration repository and start it:

```sh
git clone https://github.com/Tiedye/minecraft-server-config.git
cd minecraft-server-config
MC_PORT=25566 MC_WHITELIST=YourMinecraftName docker compose up -d
docker compose logs -f mc
```

Replace `YourMinecraftName` with your Java Edition profile name. Connect to
`HOST:25566`. The container always listens on port **25565**; `MC_PORT` changes
only the published host port. Plain `docker compose up` also starts the service,
but defaults to port 25565 and an empty whitelist: **no players can join until
added**. The server binds on all IPv4 host interfaces by default.

First startup requires outbound access to the image registry, Mojang, Fabric,
and Modrinth. It downloads the server and mods and generates a world. A failed
upstream download is a startup error, not permission to silently run without mods.

## Machine-local parameters without editing the checkout

### Recommended: an external env file

Create `~/.config/minecraft/server.env` on the machine running Docker:

```dotenv
MC_PORT=25566
MC_BIND_ADDRESS=0.0.0.0
MC_WHITELIST=YourMinecraftName,AnotherPlayer
MC_MAX_MEMORY=6G
MC_CONTAINER_MEMORY=8g
MC_TZ=America/Toronto
```

Create the parent directory first and protect the file with `chmod 600`. The
tracked `.env.example` documents every option and can be copied outside the
checkout as a starting point; do not commit your actual host configuration.

Use the external file for all Compose operations:

```sh
docker compose --env-file "$HOME/.config/minecraft/server.env" up -d
```

Or set this in the host shell and then use ordinary Compose commands:

```sh
export COMPOSE_ENV_FILES="$HOME/.config/minecraft/server.env"
docker compose up -d
docker compose ps
docker compose logs -f mc
```

Export this variable again in a new shell, or set it in the relevant shell
profile/service environment. `COMPOSE_ENV_FILES` is a Compose feature, not an
application-specific script. Explicit `--env-file` takes priority over that file
selection; exported shell variables take priority over values inside the env file.
Avoid a global export shared with unrelated Compose applications.

### One-off override

```sh
MC_PORT=25570 docker compose --env-file "$HOME/.config/minecraft/server.env" up -d
```

Persist the change in the external env file for subsequent `up` commands;
one-command environment assignments do not persist. After changing parameters,
use `up -d` to recreate as needed, not `restart` alone. Keep using the same
configuration and project name to address the same server and data volume.

A gitignored `.env` beside `compose.yaml` is also supported, but is not necessary.
The service-level Compose `env_file:` option is **not** how host port
interpolation is configured; use shell variables, `--env-file`, or
`COMPOSE_ENV_FILES` as shown above.

## Included stack

| Component | Pinned version | Role |
|---|---|---|
| Minecraft | 26.4.1 | Dedicated Java Edition server |
| Fabric Loader | 0.20.1 | Mod loader |
| Fabric server launcher | 2.0.1 | Fabric launcher |
| Fabric API | 0.170.1+26.4.1 | Mod dependencies |
| Lithium | mc26.4-0.27.1-fabric | Game-logic optimization |
| FerriteCore | 9.0.0-fabric | Memory optimization |
| spark | 1.10.203-fabric | Profiling |
| Chunky | 1.5.123, Fabric build | On-demand chunk pre-generation |
| Distant Horizons | 3.5.0-26.4.1 | Distant terrain data for matching DH clients |

`mods/base.txt` contains **exact Modrinth version IDs**, not moving `latest`
selectors. `versions.lock.json` records human-readable versions and upstream
links. The image reads the listing file and downloads the JARs into `/data/mods`.
No Minecraft or third-party mod binaries are redistributed in this repository.

The owner has confirmed the deployed server/client setup works. It has **not
been boot-tested in the authoring environment**. See [validation](docs/VALIDATION.md)
for the distinction between user-reported gameplay checks and automated tests.

### Optional C2ME

C2ME `0.4.2-alpha.0.175+26.4.1` is pinned in `mods/c2me.txt` but disabled by default.
Test it against a disposable world before using it on a live server. To enable,
add this to the external env file and run `docker compose up -d`:

```dotenv
MC_EXTRA_MODRINTH_PROJECTS=@/opt/minecraft-mods/c2me.txt
```

Remove that setting and run `up -d` to disable it. The image manages cleanup of
previously downloaded Modrinth mods. This does not undo any world changes;
retain a pre-experiment backup. Extra mods also require explicitly specifying
all their dependencies because automatic dependency downloads are disabled.

Distant Horizons LOD streaming is included; Voxy and unofficial Voxy bridges are
not installed. Clients without DH can still join normally. Sodium and Mod Menu
belong only in the separate client pack, not on this dedicated server.

## Main options

| Variable | Default | Meaning |
|---|---|---|
| `MC_PORT` | `25565` | Published host TCP port |
| `MC_BIND_ADDRESS` | `0.0.0.0` | Host IPv4 address to bind |
| `MC_WHITELIST` | empty | Comma-separated allowed Java usernames |
| `MC_OPS` | empty | Comma-separated operator usernames; leave empty unless needed |
| `MC_ENABLE_WHITELIST` | `TRUE` | Access control; disabling allows authenticated users to join |
| `MC_INIT_MEMORY` | `2G` | Initial Java heap |
| `MC_MAX_MEMORY` | `6G` | Maximum Java heap |
| `MC_CONTAINER_MEMORY` | `8g` | Total container memory ceiling; leave room above the heap |
| `MC_VIEW_DISTANCE` | `10` | Normal chunk view distance |
| `MC_SIMULATION_DISTANCE` | `6` | Simulation distance |
| `MC_DATA_SOURCE` | `minecraft-data` | Default named volume, or an **absolute host directory** |
| `MC_IMAGE` | `itzg/minecraft-server:java25` | Image reference; a digest can be used |
| `COMPOSE_PROJECT_NAME` | `minecraft-fabric-server` | Separates containers, network, and named volume |

See `.env.example` for MOTD, difficulty, game mode, player limit, seed, timezone,
UID/GID, and optional mod settings. The game and mod versions are intentionally
not independent host overrides: change and validate the complete version set.

## Data and administration

Worlds, downloaded mods, configuration, and player data live in the Docker named
volume `minecraft-fabric-server_minecraft-data` by default, **not in Git**.
`docker compose down` preserves it; **`down -v` deletes it**. Do not use `-v` on
an existing world unless permanent deletion is intended.

`MC_DATA_SOURCE=/srv/minecraft/data` selects a host bind mount instead. Use an
absolute path, create the directory before startup, and make it writable for
`MC_UID`/`MC_GID`. Switching the value or project name does not migrate data.
Do not point two servers at the same directory or volume.

RCON is enabled for administration but **not published to the host**. The image
generates its password; there is no shared default credential in this repo.

```sh
docker compose exec mc rcon-cli list
docker compose exec mc rcon-cli whitelist add YourMinecraftName
```

Whitelist/operator lists use merge semantics so console-added entries survive
restarts. Removing a name from the external env file alone does **not** revoke
access; remove it there **and** issue `whitelist remove NAME` or `deop NAME`.

Use the chosen `COMPOSE_ENV_FILES` setting with the helpers too:

```sh
./scripts/mc ps
./scripts/mc exec mc rcon-cli list
./scripts/backup.sh
```

`backup.sh` deliberately stops the server, archives all of `/data` from the
existing container using read-only mounts, and restarts it if it was running.
Players disconnect during this operation. The archive is written outside the
checkout, under `${XDG_STATE_HOME:-$HOME/.local/state}/minecraft-fabric-server/backups`.
Set **exported** `MC_BACKUP_DIR` to change that location. Backups are not uploaded
or scheduled automatically. Maintain an off-host copy and test restoration.

Read [operations](docs/OPERATIONS.md) before upgrading or restoring.

## Validation

```sh
./scripts/check.sh
python3 scripts/verify-versions.py
# Also download upstream JARs to check their published SHA-512 digests:
python3 scripts/verify-versions.py --download
```

The first command runs shell syntax/unit checks plus real Compose configuration
tests when Docker Compose is available. The other commands need network access.
Compatibility metadata is not proof of a successful boot or a client join.

## Public repository; private runtime data

This repository contains reusable configuration, pinned upstream version IDs,
scripts, tests and documentation. It contains no host credentials, player lists,
server logs, world saves or mod binaries. Public visibility does not require the
running server to allow public joins: the whitelist is enabled by default.

Keep actual machine settings outside the checkout using `COMPOSE_ENV_FILES` or
`--env-file`. The `.gitignore` excludes local env files, secret/key files, default
runtime directories, server properties, common player-list files, logs, world
files and backups. It is a safeguard, not a secret scanner: ignored files can be
force-added, and previously committed files remain in Git history. Review
`git diff --cached` before publishing changes. Never post unredacted server
properties, backups or diagnostic output in public issues.

GitHub Actions validates configuration and builds/publishes the client pack.
It does not deploy or boot Minecraft, access your host, or receive host-local
settings. The optional `scripts/publish-github.sh` helper is retained for initial publication
of a **separate private copy**, not for operating this existing repository.

## Upstream documentation

- [Docker Compose interpolation](https://docs.docker.com/compose/how-tos/environment-variables/variable-interpolation/)
- [Compose predefined environment variables](https://docs.docker.com/compose/how-tos/environment-variables/envvars/)
- [itzg Fabric configuration](https://docker-minecraft-server.readthedocs.io/en/latest/types-and-platforms/server-types/fabric/)
- [itzg Modrinth downloads](https://docker-minecraft-server.readthedocs.io/en/latest/mods-and-plugins/modrinth/)
- [itzg server properties and RCON](https://docker-minecraft-server.readthedocs.io/en/latest/configuration/server-properties/)
- [GitHub CLI repository creation](https://cli.github.com/manual/gh_repo_create)

Not an official Minecraft product. Not approved by or associated with Mojang or Microsoft.
