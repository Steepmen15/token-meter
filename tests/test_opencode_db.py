# -*- coding: utf-8 -*-
import tempfile
import unittest
from datetime import datetime, timedelta
from pathlib import Path

from tokemeter.sources.opencode_db import collect_opencode_usage

from tests.helpers import create_db, make_message


class OpenCodeDbTests(unittest.TestCase):
    def test_groups_by_provider_and_model(self):
        now = datetime(2026, 5, 10, 12, 0, 0)
        rows = [
            ("assistant", make_message("rusapi", "model-a", now, input=100, output=10, reasoning=5, cache_read=1000, cache_write=50, cost=0.5)),
            ("assistant", make_message("rusapi", "model-a", now, input=200, output=20)),
            ("assistant", make_message("rusapi", "model-b", now, input=50, output=5)),
            ("user", {"role": "user", "text": "hello"}),
            ("assistant", make_message("opencode", "free-model", now, input=0, output=0)),
            ("idle", {"role": "assistant"}),
        ]
        with tempfile.TemporaryDirectory() as tmp:
            db = create_db(Path(tmp) / "opencode.db", rows)
            providers, warnings = collect_opencode_usage(db)

        self.assertEqual(warnings, [])
        by_id = {p.provider_id: p for p in providers}
        self.assertEqual(set(by_id), {"rusapi"})
        rus = by_id["rusapi"]
        self.assertEqual(rus.name, "rusAPI")
        self.assertEqual(rus.totals.requests, 3)
        self.assertEqual(rus.totals.input, 350)
        self.assertEqual(rus.totals.output, 35)
        self.assertEqual(rus.totals.reasoning, 5)
        self.assertEqual(rus.totals.cache_read, 1000)
        self.assertEqual(rus.totals.cache_write, 50)
        self.assertAlmostEqual(rus.totals.cost, 0.5)
        self.assertEqual(rus.totals.total, 350 + 35 + 1000 + 50)
        self.assertEqual([m.model for m in rus.models], ["model-a", "model-b"])
        # total = input + output + cache_read + cache_write; reasoning is kept separately
        self.assertEqual(rus.models[0].totals.reasoning, 5)
        self.assertEqual(rus.models[0].totals.total, 300 + 30 + 1000 + 50)

    def test_start_filter(self):
        now = datetime(2026, 5, 10, 12, 0, 0)
        old = now - timedelta(days=10)
        rows = [
            ("assistant", make_message("rusapi", "m", old, input=999)),
            ("assistant", make_message("rusapi", "m", now, input=1)),
        ]
        with tempfile.TemporaryDirectory() as tmp:
            db = create_db(Path(tmp) / "opencode.db", rows)
            start_ms = int((now - timedelta(days=6)).timestamp() * 1000)
            providers, _ = collect_opencode_usage(db, start_ms)
            all_providers, _ = collect_opencode_usage(db, None)

        self.assertEqual(providers[0].totals.input, 1)
        self.assertEqual(all_providers[0].totals.input, 1000)

    def test_legacy_message_table(self):
        now = datetime(2026, 5, 10, 12, 0, 0)
        rows = [
            ("assistant", make_message("openrouter", "legacy-model", now, input=10, output=2)),
            ("assistant", make_message("openrouter", "legacy-model", now, input=20, output=4)),
            ("user", {"role": "user"}),
        ]
        with tempfile.TemporaryDirectory() as tmp:
            db = create_db(Path(tmp) / "opencode.db", rows, schema="legacy")
            providers, warnings = collect_opencode_usage(db)

        self.assertEqual(warnings, [])
        self.assertEqual(len(providers), 1)
        self.assertEqual(providers[0].provider_id, "openrouter")
        self.assertEqual(providers[0].name, "OpenRouter")
        self.assertEqual(providers[0].totals.input, 30)
        self.assertEqual(providers[0].totals.requests, 2)

    def test_missing_database_returns_warning(self):
        providers, warnings = collect_opencode_usage(Path("definitely-missing") / "opencode.db")
        self.assertEqual(providers, [])
        self.assertEqual(len(warnings), 1)
        self.assertIn("не найдена", warnings[0])


if __name__ == "__main__":
    unittest.main()
