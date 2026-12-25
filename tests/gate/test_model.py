"""Tests of the model switch, in a temporary home: no server and no download."""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))

import model  # noqa: E402

OTHER = """label = "Other"
id = "other-7b"
server = "external"
base_url = "http://127.0.0.1:1234/v1"
context = 65536
max_tokens = 8192
"""


class Switch(unittest.TestCase):
    def setUp(self) -> None:
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.home = Path(folder.name) / "home"
        self.home.mkdir()
        profiles = Path(folder.name) / "models"
        profiles.mkdir()
        real = (model.PROFILES / "qwen4.toml").read_text()
        (profiles / "qwen4.toml").write_text(real)
        (profiles / "other.toml").write_text(OTHER)
        (profiles / "bad.toml").write_text(OTHER + "contxt = 1\n")
        patch = mock.patch.object(model, "PROFILES", profiles)
        patch.start()
        self.addCleanup(patch.stop)

    def pi(self) -> tuple[dict, dict]:  # type: ignore[type-arg]
        agent = self.home / "coding/pi/agent"
        return (json.loads((agent / "models.json").read_text()),
                json.loads((agent / "settings.json").read_text()))  # fmt: skip

    def test_the_default_keeps_the_names_t3_code_uses(self) -> None:
        self.assertEqual(model.active(self.home), "qwen4")
        model.use("qwen4", self.home)
        models, settings = self.pi()
        server = models["providers"]["omlx"]
        self.assertEqual(server["models"][0]["id"], "Qwen4-35B-A3B-oQ3e-mtp")
        self.assertEqual(server["apiKey"], f"!cat {self.home}/omlx.key")
        self.assertEqual(settings["defaultProvider"], "omlx")

    def test_another_server_needs_only_a_profile(self) -> None:
        model.use("other", self.home)
        models, settings = self.pi()
        self.assertEqual(model.active(self.home), "other")
        self.assertEqual(models["providers"]["other"]["baseUrl"], "http://127.0.0.1:1234/v1")
        self.assertEqual(settings["defaultModel"], "other-7b")

    def test_a_wrong_profile_changes_nothing(self) -> None:
        for name in ("bad", "missing"):
            with self.assertRaises(SystemExit):
                model.use(name, self.home)
        self.assertFalse((self.home / "coding").exists())
