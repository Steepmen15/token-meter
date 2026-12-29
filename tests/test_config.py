# -*- coding: utf-8 -*-
import json
import os
import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from tokemeter.config import (
    connected_provider_ids,
    has_gemini_key,
    provider_display_name,
    read_openrouter_key,
    read_rusapi_credentials,
)

ENV_OFF = {
    "OPENROUTER_API_KEY": "",
    "OPENCODE_ZEN_TOKEN": "",
    "OPENCODE_API_KEY": "",
    "RUSAPI_API_KEY": "",
    "RUSAPI_BASE_URL": "",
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


    def test_reads_opencode2_providers_with_settings(self):
        # OpenCode 2.x keeps custom providers under `providers` and their
        # credentials under `settings` (old configs use `provider`/`options`).
        config_dir = self.dir / "cfg2"
        config_dir.mkdir()
        (config_dir / "opencode.json").write_text(
            json.dumps(
                {
                    "provider": {},
                    "providers": {
                        "tokenaut": {"settings": {"apiKey": "tokenaut-key"}},
                        "rusapi": {
                            "settings": {"baseURL": "https://new.example/v1", "apiKey": "rusapi-key"}
                        },
                        "openrouter": {"settings": {"apiKey": "openrouter-key"}},
                        "google": {"settings": {"apiKey": "google-key"}},
                    },
                }
            ),
            encoding="utf-8",
        )
        env = dict(ENV_OFF, OPENCODE_CONFIG_DIR=str(config_dir))
        missing_db = self.dir / "missing.db"
        with mock.patch.dict(os.environ, env):
            ids = connected_provider_ids(missing_db)
            base, key = read_rusapi_credentials(missing_db)
            self.assertEqual(read_openrouter_key(missing_db), "openrouter-key")
            self.assertTrue(has_gemini_key(missing_db))
        self.assertIn("tokenaut", ids)
        self.assertEqual(ids, {"tokenaut", "rusapi", "openrouter", "google"})
        self.assertEqual((base, key), ("https://new.example/v1", "rusapi-key"))
        self.assertEqual(provider_display_name("tokenaut"), "Tokenaut")

    def test_legacy_provider_options_still_read_and_env_wins(self):
        config_dir = self.dir / "cfg3"
        config_dir.mkdir()
        (config_dir / "opencode.json").write_text(
            json.dumps(
                {
                    "provider": {
                        "rusapi": {
                            "options": {"baseURL": "https://legacy.example/v1", "apiKey": "legacy-key"}
                        }
                    }
                }
            ),
            encoding="utf-8",
        )
        env = dict(ENV_OFF, OPENCODE_CONFIG_DIR=str(config_dir))
        with mock.patch.dict(os.environ, env):
            self.assertEqual(
                read_rusapi_credentials(self.dir / "missing.db"),
                ("https://legacy.example/v1", "legacy-key"),
            )
        env = dict(
            env,
            RUSAPI_API_KEY="env-key",
            RUSAPI_BASE_URL="https://env.example/v1",
        )
        with mock.patch.dict(os.environ, env):
            self.assertEqual(
                read_rusapi_credentials(self.dir / "missing.db"),
                ("https://env.example/v1", "env-key"),
            )
        env = dict(env, RUSAPI_API_KEY="", RUSAPI_BASE_URL="")
        with mock.patch.dict(os.environ, env):
            base, _key = read_rusapi_credentials(self.dir / "missing.db")
            self.assertEqual(base, "https://legacy.example/v1")


if __name__ == "__main__":
    unittest.main()
