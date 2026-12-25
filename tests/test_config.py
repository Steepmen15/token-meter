# -*- coding: utf-8 -*-
import base64
import gzip
import json
import os
import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from tokemeter.config import (
    connected_provider_ids,
    load_provider_catalog,
)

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


def _catalog_value(providers):
    """Build the compressed catalog value the way OpenCode 2.x stores it."""
    data = [
        {"info": {"id": pid, "name": name}, "models": {}, "environment": []}
        for pid, name in providers
    ]
    raw = json.dumps(data).encode("utf-8")
    return json.dumps({"base": base64.b64encode(gzip.compress(raw)).decode("ascii")})


def _make_kv_db(path: Path, values: dict[str, str], credentials: list[tuple[str, int]] | None = None) -> Path:
    con = sqlite3.connect(str(path))
    try:
        con.execute("create table kv (key text primary key, value text)")
        for key, value in values.items():
            con.execute("insert into kv (key, value) values (?, ?)", (key, value))
        if credentials is not None:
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


class ProviderCatalogTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def test_reads_compressed_catalog_from_kv(self):
        db = _make_kv_db(
            self.dir / "opencode.db",
            {
                "models-dev:v10:catalog": _catalog_value(
                    [("zeta", "Zeta AI"), ("alpha", "Alpha AI"), ("openai", "OpenAI")]
                ),
                "models-dev:v10:catalog:meta": json.dumps({"version": "2.6.7"}),
                "other": "ignored",
            },
        )
        catalog = load_provider_catalog(db)
        self.assertEqual(catalog, [("alpha", "Alpha AI"), ("openai", "OpenAI"), ("zeta", "Zeta AI")])

    def test_falls_back_to_builtin_list_when_db_or_cache_is_missing(self):
        fallback = load_provider_catalog(self.dir / "missing.db")
        ids = dict(fallback)
        self.assertEqual(ids.get("openrouter"), "OpenRouter")
        self.assertEqual(ids.get("opencode"), "OpenCode Zen")
        self.assertEqual(ids.get("rusapi"), "rusAPI")
        # Names are unique: the "gemini" alias does not duplicate Google Gemini.
        names = [name for _, name in fallback]
        self.assertEqual(len(names), len(set(names)))

        db = _make_kv_db(self.dir / "empty.db", {"models-dev:v10:catalog": "{not json"})
        self.assertEqual(load_provider_catalog(db), fallback)

    def test_connected_provider_ids_reads_env_config_and_active_credentials(self):
        config_dir = self.dir / "cfg"
        config_dir.mkdir()
        (config_dir / "opencode.json").write_text(
            json.dumps({"provider": {"rusapi": {"options": {}}}, "model": "x"}), encoding="utf-8"
        )
        db = _make_kv_db(
            self.dir / "opencode.db",
            {},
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
