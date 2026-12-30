"""Offline tests for the pinned client pack; no downloaded mods or game launch."""
from __future__ import annotations
import copy
import hashlib
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest
import zipfile

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("client_build", ROOT / "client/build.py")
assert spec and spec.loader
build = importlib.util.module_from_spec(spec)
spec.loader.exec_module(build)
LOCK = json.loads((ROOT / "client/pack.lock.json").read_text())
SERVER = json.loads((ROOT / "versions.lock.json").read_text())


def fixture():
    result = []
    for mod in LOCK["mods"]:
        result.append({"id": mod["version_id"], "project_id": mod["project_id"],
            "version_number": mod["version"], "version_type": mod["release_type"],
            "loaders": ["fabric"], "game_versions": [LOCK["minecraft"]], "dependencies": [],
            "files": [{"filename": mod["project"] + ".jar", "primary": True,
                "url": "https://cdn.modrinth.com/data/test/" + mod["project"] + ".jar",
                "hashes": {"sha1": hashlib.sha1(b"test").hexdigest(),
                           "sha512": hashlib.sha512(b"test").hexdigest()}, "size": 4}]})
    return result


class ClientPackTests(unittest.TestCase):
    def test_client_server_pins_match(self):
        build.validate_lock(LOCK, SERVER)

    def test_mismatched_shared_mod_is_rejected(self):
        lock = copy.deepcopy(LOCK)
        lock["mods"][0]["version_id"] = "ABCDEFGH"
        with self.assertRaises(ValueError):
            build.validate_lock(lock, SERVER)

    def test_only_intended_mods(self):
        self.assertEqual({m["project"] for m in LOCK["mods"]},
                         {"fabric-api", "distanthorizons", "sodium", "ferrite-core", "modmenu", "placeholder-api"})
        self.assertEqual(LOCK["java"], 25)

    def test_mrpack_index(self):
        index = build.make_index(LOCK, fixture())
        self.assertEqual(index["formatVersion"], 1)
        self.assertEqual(index["dependencies"], {"minecraft": SERVER["minecraft"],
                                                "fabric-loader": SERVER["fabric_loader"]})
        self.assertEqual(len(index["files"]), 6)
        for file in index["files"]:
            self.assertEqual(file["env"]["server"], "unsupported")
            self.assertEqual(set(file["hashes"]), {"sha1", "sha512"})

    def test_wrong_game_and_loader_rejected(self):
        for key, value in (("game_versions", ["1.20.1"]), ("loaders", ["neoforge"])):
            with self.subTest(key=key):
                metadata = fixture()
                metadata[0][key] = value
                with self.assertRaises(ValueError):
                    build.make_index(LOCK, metadata)

    def test_wrong_version_rejected(self):
        metadata = fixture()
        metadata[0]["id"] = "BAD"
        with self.assertRaises(ValueError):
            build.make_index(LOCK, metadata)

    def test_missing_required_dependency_rejected(self):
        metadata = fixture()
        metadata[0]["dependencies"] = [{"dependency_type": "required", "project_id": "missing"}]
        with self.assertRaises(ValueError):
            build.make_index(LOCK, metadata)

    def test_present_required_dependency_accepted(self):
        metadata = fixture()
        metadata[1]["dependencies"] = [{"dependency_type": "required", "project_id": metadata[0]["project_id"]}]
        build.make_index(LOCK, metadata)

    def test_incompatible_dependency_rejected(self):
        metadata = fixture()
        metadata[1]["dependencies"] = [{"dependency_type": "incompatible", "version_id": metadata[0]["id"]}]
        with self.assertRaises(ValueError):
            build.make_index(LOCK, metadata)

    def test_unsafe_downloads_and_filenames_rejected(self):
        for key, value in (("filename", "../evil.jar"), ("url", "http://cdn.modrinth.com/evil.jar"),
                           ("url", "https://example.com/evil.jar"), ("size", -1)):
            with self.subTest(key=key, value=value):
                metadata = fixture()
                metadata[0]["files"][0][key] = value
                with self.assertRaises(ValueError):
                    build.make_index(LOCK, metadata)

    def test_missing_hash_rejected(self):
        metadata = fixture()
        del metadata[0]["files"][0]["hashes"]["sha512"]
        with self.assertRaises(ValueError):
            build.make_index(LOCK, metadata)

    def test_deterministic_archive_and_private_data_exclusion(self):
        with tempfile.TemporaryDirectory() as directory:
            a, b = Path(directory) / "a.mrpack", Path(directory) / "b.mrpack"
            index = build.make_index(LOCK, fixture())
            build.write_pack(index, a)
            build.write_pack(index, b)
            self.assertEqual(a.read_bytes(), b.read_bytes())
            with zipfile.ZipFile(a) as archive:
                self.assertEqual(set(archive.namelist()), {"modrinth.index.json",
                    "client-overrides/CLIENT-README.txt", "client-overrides/config/modmenu.json"})
                self.assertEqual(json.loads(archive.read("modrinth.index.json")), index)
                self.assertFalse(json.loads(archive.read("client-overrides/config/modmenu.json"))["update_checker"])


if __name__ == "__main__":
    unittest.main()
