# -*- coding: utf-8 -*-
import json
import os
import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from tokemeter.config import connected_provider_ids

ENV_OFF = {
    "OPENROUTER_API_KEY": "",
    "OPENCODE_ZEN_TOKEN": "",
    "OPENCODE_API_KEY": "",
    "RUSAPI_API_KEY": "",
    "GEMINI_API_KEY": "",
    "GOOGLE_API_KEY": "",
    "OPENAI_API_KEY": "",
    "ANTHROPIC_API_KEY": "",
    "DEEPSEEK_API_KEY": "",
}


def _make_credentials_db(path: Path, credentials: list[tuple[str, int]]) -> Path:
    con = sqlite3.connect(str(path))
    try:
        con.execute("create table credential (integration_id text, label text, value text, active integer)")
        for integration, active in credentials:
            con.execute(
                "insert into credential (integration_id, label, value, active) values (?, ?, ?, ?)",
                (integration, "label", "{}", active),
            )
        con.commit()
    finally:
        con.close()
    return path


class ConnectedProvidersTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def test_reads_env_config_and_active_credentials(self):
        config_dir = self.dir / "cfg"
        config_dir.mkdir()
        (config_dir / "opencode.json").write_text(
            json.dumps({"provider": {"rusapi": {"options": {}}}, "model": "x"}), encoding="utf-8"
        )
        db = _make_credentials_db(
            self.dir / "opencode.db",
            credentials=[
                ("openrouter", 1),
                ("openrouter", 0),
                ("opencode", 1),
                ("google", 1),
                ("mcp_gmail", 1),
            ],
        )
        env = dict(ENV_OFF, OPENCODE_CONFIG_DIR=str(config_dir))
        with mock.patch.dict(os.environ, env):
            ids = connected_provider_ids(db)
        # Inactive credentials are ignored, MCP integrations are not providers.
        self.assertEqual(ids, {"rusapi", "openrouter", "opencode", "google"})

        # Environment variables count even without a config or a database.
        env = dict(ENV_OFF, OPENROUTER_API_KEY="x", GEMINI_API_KEY="y", OPENCODE_CONFIG_DIR=str(self.dir / "none"))
        with mock.patch.dict(os.environ, env):
            self.assertEqual(connected_provider_ids(self.dir / "missing.db"), {"openrouter", "google"})

        # Nothing set, nothing configured: an empty set, no exception.
        env = dict(ENV_OFF, OPENCODE_CONFIG_DIR=str(self.dir / "none"))
        with mock.patch.dict(os.environ, env):
            self.assertEqual(connected_provider_ids(self.dir / "missing.db"), set())


if __name__ == "__main__":
    unittest.main()
