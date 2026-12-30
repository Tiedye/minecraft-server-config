#!/usr/bin/env python3
"""Build a pinned Prism-compatible mrpack using Python 3.10+ and Modrinth.

No mod JARs are redistributed. --verify-downloads also downloads each JAR into
memory, checks its published SHA-1/SHA-512/size, and discards it. This is not a
Minecraft boot test. The source lock uses exact version IDs, never latest.
"""
from __future__ import annotations
import argparse
import hashlib
import json
from pathlib import Path
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import zipfile

ROOT = Path(__file__).resolve().parents[1]
CLIENT = ROOT / "client"
USER_AGENT = "Tiedye-minecraft-server-config/1.0 (client-pack-builder)"
OVERRIDES = ("CLIENT-README.txt", "config/modmenu.json")


def fetch_json(url: str):
    for attempt in range(3):
        try:
            request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
            with urllib.request.urlopen(request, timeout=30) as response:
                return json.load(response)
        except (urllib.error.URLError, TimeoutError, ValueError):
            if attempt == 2:
                raise
            time.sleep(2 ** attempt)
    raise RuntimeError("unreachable")


def validate_lock(lock: dict, server: dict) -> None:
    if not re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+", lock["version"]):
        raise ValueError("Pack version must be MAJOR.MINOR.PATCH")
    for key in ("minecraft", "fabric_loader", "java"):
        if lock[key] != server[key]:
            raise ValueError(f"Client/server {key} mismatch")
    mods = lock["mods"]
    for key in ("project_id", "version_id", "project"):
        if len({m[key] for m in mods}) != len(mods):
            raise ValueError(f"Duplicate {key} in client lock")
    server_mods = {m["project_id"]: m for m in server["mods"]}
    for mod in mods:
        if not all(re.fullmatch(r"[A-Za-z0-9]{8}", mod[k]) for k in ("project_id", "version_id")):
            raise ValueError("Invalid Modrinth ID")
        if mod["project_id"] in server_mods and mod["version_id"] != server_mods[mod["project_id"]]["version_id"]:
            raise ValueError(f"Client/server pin mismatch: {mod['project']}")
    if not any(m["project"] == "distanthorizons" for m in mods):
        raise ValueError("Distant Horizons is missing")


def select_file(item: dict, metadata: dict, minecraft: str) -> dict:
    expected = {"id": item["version_id"], "project_id": item["project_id"],
                "version_number": item["version"], "version_type": item["release_type"]}
    for key, value in expected.items():
        if metadata.get(key) != value:
            raise ValueError(f"{item['project']}: unexpected {key}: {metadata.get(key)!r}")
    if "fabric" not in metadata.get("loaders", []) or minecraft not in metadata.get("game_versions", []):
        raise ValueError(f"{item['project']}: Fabric/{minecraft} compatibility not declared")
    jars = [f for f in metadata.get("files", []) if f.get("filename", "").endswith(".jar")]
    primary = [f for f in jars if f.get("primary")]
    if len(primary) == 1:
        file = primary[0]
    elif len(jars) == 1:
        file = jars[0]
    else:
        raise ValueError(f"{item['project']}: no unambiguous primary JAR")
    if not re.fullmatch(r"[A-Za-z0-9_+.() -]+\.jar", file["filename"]):
        raise ValueError("Unsafe JAR filename")
    url = urllib.parse.urlsplit(file["url"])
    if url.scheme != "https" or url.netloc != "cdn.modrinth.com" or any(c.isspace() for c in file["url"]):
        raise ValueError("Only official HTTPS Modrinth CDN downloads are permitted")
    for key, length in (("sha1", 40), ("sha512", 128)):
        if not re.fullmatch(rf"[0-9a-f]{{{length}}}", file.get("hashes", {}).get(key, "")):
            raise ValueError(f"Missing/invalid {key}")
    if type(file.get("size")) is not int or not 0 < file["size"] <= 512 * 1024 * 1024:
        raise ValueError("Invalid download size")
    return file


def validate_dependencies(metadata: list[dict]) -> None:
    projects = {m["project_id"] for m in metadata}
    versions = {m["id"] for m in metadata}
    for mod in metadata:
        for dep in mod.get("dependencies", []):
            kind = dep.get("dependency_type")
            if kind == "required":
                if dep.get("version_id"):
                    present = dep["version_id"] in versions
                else:
                    present = bool(dep.get("project_id")) and dep["project_id"] in projects
                if not present:
                    raise ValueError(f"{mod['id']}: required dependency not pinned: {dep}")
            elif kind == "incompatible":
                present = dep["version_id"] in versions if dep.get("version_id") else dep.get("project_id") in projects
                if present:
                    raise ValueError(f"Incompatible mods in pack: {mod['id']} / {dep}")


def verify_download(file: dict) -> None:
    digests = {"sha1": hashlib.sha1(), "sha512": hashlib.sha512()}
    size = 0
    request = urllib.request.Request(file["url"], headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(request, timeout=90) as response:
        while chunk := response.read(1024 * 1024):
            size += len(chunk)
            if size > file["size"]:
                raise ValueError("Download exceeds declared size")
            for digest in digests.values():
                digest.update(chunk)
    if size != file["size"] or any(d.hexdigest() != file["hashes"][k] for k, d in digests.items()):
        raise ValueError(f"Download integrity failure: {file['filename']}")


def make_index(lock: dict, metadata: list[dict]) -> dict:
    if len(metadata) != len(lock["mods"]):
        raise ValueError("Incomplete metadata")
    files = []
    for item, meta in zip(lock["mods"], metadata):
        file = select_file(item, meta, lock["minecraft"])
        files.append({"path": "mods/" + file["filename"],
                      "hashes": {k: file["hashes"][k] for k in ("sha1", "sha512")},
                      "env": {"client": "required", "server": "unsupported"},
                      "downloads": [file["url"]], "fileSize": file["size"]})
    if len({f["path"] for f in files}) != len(files):
        raise ValueError("Conflicting destination filenames")
    validate_dependencies(metadata)
    return {"formatVersion": 1, "game": "minecraft", "versionId": lock["version"],
            "name": lock["name"], "summary": "Pinned Fabric client with Distant Horizons; no shaders.",
            "files": sorted(files, key=lambda f: f["path"]),
            "dependencies": {"minecraft": lock["minecraft"], "fabric-loader": lock["fabric_loader"]}}


def write_pack(index: dict, destination: Path) -> None:
    entries = {"modrinth.index.json": (json.dumps(index, indent=2) + "\n").encode()}
    # Never recursively export an instance or copy arbitrary local files.
    for name in OVERRIDES:
        entries["client-overrides/" + name] = (CLIENT / "overrides" / name).read_bytes()
    destination.parent.mkdir(parents=True, exist_ok=True)
    temp = destination.with_suffix(".tmp")
    try:
        with zipfile.ZipFile(temp, "w", compression=zipfile.ZIP_STORED) as archive:
            for name, content in sorted(entries.items()):
                info = zipfile.ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0))
                info.create_system = 3
                info.external_attr = 0o100644 << 16
                archive.writestr(info, content)
        temp.replace(destination)
    finally:
        temp.unlink(missing_ok=True)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify-downloads", action="store_true")
    parser.add_argument("--output-dir", type=Path, default=CLIENT / "dist")
    args = parser.parse_args()
    lock = json.loads((CLIENT / "pack.lock.json").read_text())
    validate_lock(lock, json.loads((ROOT / "versions.lock.json").read_text()))
    loaders = fetch_json(f"https://meta.fabricmc.net/v2/versions/loader/{lock['minecraft']}")
    if not any(x["loader"]["version"] == lock["fabric_loader"] for x in loaders):
        raise ValueError("Pinned Fabric loader is not listed for this Minecraft version")
    metadata = []
    for item in lock["mods"]:
        meta = fetch_json("https://api.modrinth.com/v2/version/" + item["version_id"])
        file = select_file(item, meta, lock["minecraft"])
        if args.verify_downloads:
            verify_download(file)
        metadata.append(meta)
        print(f"OK {item['project']}: {item['version']} ({item['release_type']})")
    index = make_index(lock, metadata)
    path = args.output_dir / f"minecraft-client-dh-{lock['minecraft']}-v{lock['version']}.mrpack"
    write_pack(index, path)
    checksum = hashlib.sha256(path.read_bytes()).hexdigest()
    (args.output_dir / "SHA256SUMS").write_text(f"{checksum}  {path.name}\n")
    print(f"Built {path} ({path.stat().st_size} bytes)")
    print("Download metadata verified; graphical boot/server-join testing is still required.")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (ValueError, KeyError, OSError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        raise SystemExit(1)
