#!/usr/bin/env python3
"""Verify pinned mod metadata with Modrinth and runtime versions with Fabric.

Does not update files, install mods, start a server, or bypass compatibility checks.
Network access and Python 3.10+ are required. --download also validates the hashes
of upstream JAR downloads; it is not a gameplay/integration test.
"""
from __future__ import annotations
import argparse
import hashlib
import json
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
USER_AGENT = "minecraft-fabric-server-config/1.0 (version-validation)"

def fetch_json(url: str):
    for attempt in range(3):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
            with urllib.request.urlopen(req, timeout=30) as response:
                return json.load(response)
        except (urllib.error.URLError, TimeoutError, ValueError):
            if attempt == 2:
                raise
            time.sleep(2 ** attempt)
    raise RuntimeError("unreachable")

def check_mod_metadata(item: dict, metadata: dict, minecraft: str) -> None:
    expected = {"id": item["version_id"], "project_id": item["project_id"],
                "version_number": item["version"], "version_type": item["release_type"]}
    for key, value in expected.items():
        if metadata.get(key) != value:
            raise ValueError(f'{item["project"]}: {key}: expected {value!r}, got {metadata.get(key)!r}')
    if "fabric" not in metadata.get("loaders", []):
        raise ValueError(f'{item["project"]}: release does not declare Fabric compatibility')
    if minecraft not in metadata.get("game_versions", []):
        raise ValueError(f'{item["project"]}: release does not declare Minecraft {minecraft} compatibility')
    files = metadata.get("files", [])
    if not files or not any(f.get("filename", "").endswith(".jar") for f in files):
        raise ValueError(f'{item["project"]}: no downloadable JAR declared')

def verify_download(metadata: dict) -> None:
    files = metadata["files"]
    file = next((f for f in files if f.get("primary")), files[0])
    if not file["url"].startswith("https://"):
        raise ValueError("Refusing a non-HTTPS mod download")
    expected = file.get("hashes", {}).get("sha512")
    if not expected:
        raise ValueError("Download has no declared SHA-512")
    digest = hashlib.sha512()
    size = 0
    req = urllib.request.Request(file["url"], headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=60) as response:
        while chunk := response.read(1024 * 1024):
            digest.update(chunk)
            size += len(chunk)
    if digest.hexdigest() != expected or size != file["size"]:
        raise ValueError(f'Download integrity failure: {file["filename"]}')

def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--download", action="store_true", help="also download JARs to verify hashes (not saved)")
    args = parser.parse_args()
    lock = json.loads((ROOT / "versions.lock.json").read_text())
    failures = []
    for item in lock["mods"] + lock["optional_mods"]:
        try:
            metadata = fetch_json(f'https://api.modrinth.com/v2/version/{item["version_id"]}')
            check_mod_metadata(item, metadata, lock["minecraft"])
            if args.download:
                verify_download(metadata)
            print(f'OK {item["project"]}: {item["version"]} ({item["release_type"]})')
        except Exception as exc:
            failures.append(f'{item["project"]}: {exc}')
    for key, endpoint, accessor in (
        ("fabric_loader", f'/v2/versions/loader/{lock["minecraft"]}', lambda x: x["loader"]["version"]),
        ("fabric_launcher", "/v2/versions/installer", lambda x: x["version"]),
    ):
        try:
            metadata = fetch_json("https://meta.fabricmc.net" + endpoint)
            if not any(accessor(item) == lock[key] for item in metadata):
                raise ValueError(f'pinned version {lock[key]} not returned by Fabric metadata')
            print(f'OK {key}: {lock[key]}')
        except Exception as exc:
            failures.append(f"{key}: {exc}")
    if failures:
        for failure in failures:
            print("FAIL " + failure, file=sys.stderr)
        return 1
    print("Metadata checks passed. A real server boot/client-join test is still required.")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
