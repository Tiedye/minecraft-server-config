# Validation record

Prepared December 29, 2026 (America/Toronto).

## Checked during preparation

- The six pinned Modrinth version IDs, project IDs, release names, declared Fabric
  compatibility, and Minecraft 26.4.x/26.4.1 compatibility were inspected on the
  public upstream release pages. Each source is recorded in `versions.lock.json`.
- Fabric's public metadata lists loader `0.20.1` and installer/launcher `2.0.1`.
- The configuration's Fabric and Modrinth variable syntax, optional listing
  files, RCON password behavior, and Docker environment-file behavior were
  checked against upstream documentation linked from the README.
- Local shell syntax, repository consistency, metadata-verifier unit cases,
  and wrapper argument handling are covered by `scripts/check.sh`.

Local result: **14 offline unit checks passed; six real-Compose tests skipped**.
The Compose and workflow YAML also parsed successfully with a YAML parser; this
is not equivalent to Compose schema/rendering validation. An additional offline
publishing-helper test used real local Git and a mock GitHub CLI: all 18 intended
files were committed, and private-repository/push arguments were checked. It made
no GitHub request and created no remote repository.

## Not checked in the authoring environment

There is no Docker/Compose executable or Docker daemon in this environment.
Real Compose-rendering tests are therefore **skipped**, not passed. No server
was booted and no client joined. Runtime internet/DNS access is unavailable, so
`verify-versions.py --download` could not validate downloaded JAR hashes here.
Public web inspection is not equivalent to executing that verifier.

The whole version combination, generated world, optional C2ME, hardware support,
heap sizing and actual throughput must be tested on the deployment host. The
backup's Docker operations have not been exercised against a real server.

## Reproduce validation on the deployment machine

```sh
./scripts/check.sh
python3 scripts/verify-versions.py --download
export COMPOSE_ENV_FILES="$HOME/.config/minecraft/server.env"
docker compose config --quiet
docker compose up -d
docker compose ps
docker compose logs --tail=150 mc
docker compose exec -T mc rcon-cli list
```

Complete a matching-version client join, graceful save/restart, cold backup,
and isolated restore test. Run optional C2ME on a disposable world first.

## Test scope

`tests/test_compose.py` uses **the real Docker Compose CLI** to test defaults,
port/memory overrides, external env files and shell precedence,
`COMPOSE_ENV_FILES`, absolute data paths and optional C2ME. It does not implement
an imitation of Compose interpolation and does not require a Docker daemon.
GitHub Actions requires Compose to be present before running the tests.

`tests/test_repository.py` performs offline consistency and unit checks only.
These tests are useful but cannot establish game/mod runtime compatibility.

The default image tag `itzg/minecraft-server:java25` is not digest-pinned. A host
can set `MC_IMAGE` to a tested image digest without modifying tracked files.
Exact Modrinth version IDs bypass the image's automatic loader/game selection,
which is why explicit metadata verification is included; do not change an ID
without checking the version's declared loader and game compatibility.

## Public-repository publication review

The README now targets `Tiedye/minecraft-server-config`. The 18 intended text
files were reviewed for credentials and private runtime data. No such data was
found. The strengthened `.gitignore` was checked using real Git: 14 examples of
sensitive/runtime paths were excluded and four intended configuration examples
were allowed. A basic credential-pattern scan found no matches; this is not a
substitute for reviewing future changes.

The first GitHub write was rejected with HTTP 403, "Resource not accessible by
integration". No files were uploaded and no commit was created by that attempt.

### Successful authorization retry

After the GitHub app's access was updated, an initial `.gitignore` commit was
successfully created in the public repository. The same 14 offline checks were
rerun and passed; the six Docker Compose checks remained skipped locally.
The prepared configuration, helper scripts, tests and documentation are now
being published. GitHub Actions is configured to run the real Compose checks;
its result must be checked separately. This does not establish that Minecraft
boots successfully or that a client can join.
