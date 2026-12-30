"""Real Compose rendering checks. They need the CLI, but not a Docker daemon."""
from __future__ import annotations
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]

def has_compose():
    if not shutil.which("docker"):
        return False
    result = subprocess.run(["docker", "compose", "version"], capture_output=True)
    return result.returncode == 0

@unittest.skipUnless(has_compose(), "Docker Compose CLI is not installed")
class ComposeTests(unittest.TestCase):
    def render(self, overrides=None, env_file=None, via_env=False):
        env = {k: v for k, v in os.environ.items() if not k.startswith(("MC_", "COMPOSE_"))}
        env["COMPOSE_DISABLE_ENV_FILE"] = "true"
        if env_file and via_env:
            env["COMPOSE_ENV_FILES"] = str(env_file)
            env.pop("COMPOSE_DISABLE_ENV_FILE")
        env.update(overrides or {})
        command = ["docker", "compose", "--project-directory", str(ROOT), "-f", str(ROOT / "compose.yaml")]
        if env_file and not via_env:
            command.extend(["--env-file", str(env_file)])
        result = subprocess.run(command + ["config", "--format", "json"], cwd=ROOT,
                                env=env, capture_output=True, text=True, check=True)
        return json.loads(result.stdout)

    def test_defaults(self):
        config = self.render()
        service = config["services"]["mc"]
        port = service["ports"][0]
        self.assertEqual(str(port["published"]), "25565")
        self.assertEqual(port["target"], 25565)
        self.assertEqual(service["environment"]["VERSION"], "26.4.1")
        self.assertEqual(service["environment"]["ENABLE_WHITELIST"].upper(), "TRUE")
        self.assertEqual(len(service["ports"]), 1)
        # Compose versions serialize byte counts as either JSON strings or numbers.
        self.assertEqual(int(service["mem_limit"]), 8 * 1024**3)

    def test_host_port_and_memory_override(self):
        service = self.render({"MC_PORT": "25570", "MC_BIND_ADDRESS": "127.0.0.1",
                               "MC_MAX_MEMORY": "4G", "MC_CONTAINER_MEMORY": "6g"})["services"]["mc"]
        self.assertEqual(str(service["ports"][0]["published"]), "25570")
        self.assertEqual(service["ports"][0]["host_ip"], "127.0.0.1")
        self.assertEqual(service["ports"][0]["target"], 25565)
        self.assertEqual(service["environment"]["MAX_MEMORY"], "4G")
        self.assertEqual(int(service["mem_limit"]), 6 * 1024**3)

    def test_external_file_and_shell_precedence(self):
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / "machine.env"
            path.write_text("MC_PORT=25566\nMC_WHITELIST=Alice,Bob\n")
            service = self.render(env_file=path)["services"]["mc"]
            self.assertEqual(str(service["ports"][0]["published"]), "25566")
            self.assertEqual(service["environment"]["WHITELIST"], "Alice,Bob")
            service = self.render({"MC_PORT": "25571"}, env_file=path)["services"]["mc"]
            self.assertEqual(str(service["ports"][0]["published"]), "25571")

    def test_compose_env_files(self):
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / "machine.env"
            path.write_text("MC_PORT=25568\nCOMPOSE_PROJECT_NAME=minecraft-other\n")
            config = self.render(env_file=path, via_env=True)
            self.assertEqual(config["name"], "minecraft-other")
            self.assertEqual(str(config["services"]["mc"]["ports"][0]["published"]), "25568")

    def test_absolute_data_path(self):
        config = self.render({"MC_DATA_SOURCE": "/srv/minecraft/test-data"})
        data = next(v for v in config["services"]["mc"]["volumes"] if v["target"] == "/data")
        self.assertEqual(data["type"], "bind")
        self.assertEqual(data["source"], "/srv/minecraft/test-data")

    def test_optional_c2me(self):
        service = self.render({"MC_EXTRA_MODRINTH_PROJECTS": "@/opt/minecraft-mods/c2me.txt"})["services"]["mc"]
        projects = service["environment"]["MODRINTH_PROJECTS"]
        self.assertIn("@/opt/minecraft-mods/base.txt", projects)
        self.assertIn("@/opt/minecraft-mods/c2me.txt", projects)

if __name__ == "__main__":
    unittest.main()
