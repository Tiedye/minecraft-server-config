"""Offline repository checks; no Docker daemon, network or third-party packages."""
from __future__ import annotations
import importlib.util
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
LOCK = json.loads((ROOT / "versions.lock.json").read_text())
spec = importlib.util.spec_from_file_location("verify_versions", ROOT / "scripts/verify-versions.py")
assert spec and spec.loader
verify = importlib.util.module_from_spec(spec)
spec.loader.exec_module(verify)

class RepositoryTests(unittest.TestCase):
    def test_mod_list_matches_lock(self):
        expected = [f'{x["project"]}:{x["version_id"]}' for x in LOCK["mods"]]
        self.assertEqual((ROOT / "mods/base.txt").read_text().splitlines(), expected)

    def test_optional_list_matches_lock(self):
        expected = [f'{x["project"]}:{x["version_id"]}' for x in LOCK["optional_mods"]]
        self.assertEqual((ROOT / "mods/c2me.txt").read_text().splitlines(), expected)
        self.assertNotIn("c2me-fabric", (ROOT / "mods/base.txt").read_text())

    def test_unique_mod_projects_and_versions(self):
        mods = LOCK["mods"] + LOCK["optional_mods"]
        self.assertEqual(len(mods), len({x["project_id"] for x in mods}))
        self.assertEqual(len(mods), len({x["version_id"] for x in mods}))
        for mod in mods:
            self.assertRegex(mod["version_id"], r"^[A-Za-z0-9]{8}$")
            self.assertTrue(mod["source"].startswith("https://modrinth.com/"))

    def test_compose_pins_match_lock(self):
        compose = (ROOT / "compose.yaml").read_text()
        for env, key in (("VERSION", "minecraft"), ("FABRIC_LOADER_VERSION", "fabric_loader"),
                         ("FABRIC_LAUNCHER_VERSION", "fabric_launcher")):
            self.assertIn(f'      {env}: "{LOCK[key]}"', compose)
        self.assertIn('      SERVER_PORT: "25565"', compose)
        self.assertIn('      ONLINE_MODE: "TRUE"', compose)
        self.assertIn('      MODRINTH_DOWNLOAD_DEPENDENCIES: "none"', compose)

    def test_every_host_option_is_documented(self):
        options = set(re.findall(r"\$\{(MC_[A-Z_]+)", (ROOT / "compose.yaml").read_text()))
        example = (ROOT / ".env.example").read_text()
        for option in options:
            self.assertIn(option + "=", example, option)

    def test_no_binaries_or_runtime_data_in_repository(self):
        for path in ROOT.rglob("*"):
            if ".git" in path.parts or "__pycache__" in path.parts:
                continue
            self.assertNotIn(path.suffix.lower(), (".jar", ".mca", ".dat"))
        self.assertFalse((ROOT / ".env").exists())
        self.assertFalse((ROOT / "data").exists())

    def test_shell_syntax(self):
        scripts = [ROOT / "scripts/mc", *sorted((ROOT / "scripts").glob("*.sh"))]
        for script in scripts:
            result = subprocess.run(["bash", "-n", str(script)], capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stderr)

    def test_publish_allowlist_exists(self):
        text = (ROOT / "scripts/publish-github.sh").read_text()
        match = re.search(r"git add -- (.*?)\n# Preserve", text, re.S)
        self.assertIsNotNone(match)
        for name in match.group(1).replace("\\\n", " ").split():
            self.assertTrue((ROOT / name).is_file(), name)
        self.assertIn('--private --source "$ROOT"', text)
        self.assertNotIn("git add .", text)

    def test_wrapper_preserves_arguments(self):
        with tempfile.TemporaryDirectory() as td:
            docker = Path(td) / "docker"
            docker.write_text("#!/usr/bin/env python3\nimport json,sys\nprint(json.dumps(sys.argv[1:]))\n")
            docker.chmod(0o755)
            env = dict(os.environ, PATH=td + os.pathsep + os.environ["PATH"])
            result = subprocess.run(["bash", str(ROOT / "scripts/mc"), "--env-file", "/tmp/my env", "config"],
                                    env=env, cwd=td, text=True, capture_output=True, check=True)
            args = json.loads(result.stdout)
            self.assertEqual(args, ["compose", "--project-directory", str(ROOT), "-f",
                                    str(ROOT / "compose.yaml"), "--env-file", "/tmp/my env", "config"])

class MetadataVerifierTests(unittest.TestCase):
    def setUp(self):
        self.item = LOCK["mods"][0]
        self.metadata = {
            "id": self.item["version_id"], "project_id": self.item["project_id"],
            "version_number": self.item["version"], "version_type": self.item["release_type"],
            "loaders": ["fabric"], "game_versions": [LOCK["minecraft"]],
            "files": [{"filename": "test.jar"}],
        }

    def test_accepts_matching_metadata(self):
        verify.check_mod_metadata(self.item, self.metadata, LOCK["minecraft"])

    def test_rejects_wrong_version_id(self):
        self.metadata["id"] = "BAD_ID"
        with self.assertRaises(ValueError):
            verify.check_mod_metadata(self.item, self.metadata, LOCK["minecraft"])

    def test_rejects_wrong_loader(self):
        self.metadata["loaders"] = ["paper"]
        with self.assertRaises(ValueError):
            verify.check_mod_metadata(self.item, self.metadata, LOCK["minecraft"])

    def test_rejects_wrong_game(self):
        self.metadata["game_versions"] = ["1.20.1"]
        with self.assertRaises(ValueError):
            verify.check_mod_metadata(self.item, self.metadata, LOCK["minecraft"])

    def test_rejects_missing_jar(self):
        self.metadata["files"] = []
        with self.assertRaises(ValueError):
            verify.check_mod_metadata(self.item, self.metadata, LOCK["minecraft"])

if __name__ == "__main__":
    unittest.main()
