# -*- coding: utf-8 -*-
import json
import tempfile
import unittest
from datetime import datetime, timedelta
from pathlib import Path

from tokemeter.dashboard import (
    AccountSnapshot,
    build_dashboard,
    collect_accounts,
    dashboard_to_dict,
    period_start,
)
from tokemeter.model import AccountInfo, AccountLine, TokenTotals

from tests.helpers import create_db, make_message


class PeriodTests(unittest.TestCase):
    def test_period_start(self):
        now = datetime(2026, 5, 10, 15, 30, 0)
        self.assertEqual(period_start("today", now), datetime(2026, 5, 10))
        self.assertEqual(period_start("7d", now), datetime(2026, 5, 4))
        self.assertEqual(period_start("30d", now), datetime(2026, 4, 11))
        self.assertIsNone(period_start("all", now))

    def test_unknown_period_raises(self):
        with self.assertRaises(ValueError):
            build_dashboard("yesterday")


class TotalsTests(unittest.TestCase):
    def test_total_includes_cache_but_not_reasoning(self):
        t = TokenTotals(input=10, output=20, reasoning=7, cache_read=100, cache_write=5)
        self.assertEqual(t.total, 135)

    def test_total_override_survives_add(self):
        db = TokenTotals(requests=1, input=10, output=5)
        zen = TokenTotals(requests=2, total_override=1000)
        db.add(zen)
        self.assertEqual(db.total, 1015)
        self.assertEqual(db.requests, 3)
        self.assertEqual(db.input, 10)


class BuildDashboardTests(unittest.TestCase):
    def setUp(self):
        self.now = datetime(2026, 5, 10, 12, 0, 0)
        self.tmp = tempfile.TemporaryDirectory()
        rows = [
            ("assistant", make_message("rusapi", "model-a", self.now - timedelta(hours=1), input=100, output=10, cost=0.25)),
            ("assistant", make_message("rusapi", "model-a", self.now - timedelta(days=3), input=50, output=5, cost=0.5)),
            ("assistant", make_message("rusapi", "model-b", self.now - timedelta(days=40), input=1000, output=100)),
            ("assistant", make_message("openrouter", "or-model", self.now - timedelta(hours=2), input=7, output=3)),
            ("assistant", make_message("opencode", "free-model", self.now - timedelta(hours=2), input=9, output=1)),
        ]
        self.db = create_db(Path(self.tmp.name) / "opencode.db", rows)
        self.accounts = [
            AccountInfo(provider_id="rusapi", name="rusAPI", lines=[AccountLine("Баланс", "100,00 ₽")]),
            AccountInfo(provider_id="opencode", name="OpenCode Zen", lines=[AccountLine("Баланс", "$0.00")]),
        ]

    def tearDown(self):
        self.tmp.cleanup()

    def test_7d_without_zen_api_uses_db(self):
        snap = AccountSnapshot(accounts=self.accounts, zen_days=None)
        data = build_dashboard("7d", db_path=self.db, now=self.now, snapshot=snap)

        by_id = {p.provider_id: p for p in data.tokens}
        self.assertEqual(set(by_id), {"rusapi", "openrouter", "opencode"})
        self.assertEqual(by_id["rusapi"].totals.input, 150)
        self.assertEqual(by_id["rusapi"].totals.requests, 2)
        self.assertAlmostEqual(by_id["rusapi"].totals.cost, 0.75)
        self.assertEqual(by_id["opencode"].totals.total, 10)
        self.assertTrue(by_id["opencode"].breakdown)
        self.assertIn("management", by_id["openrouter"].note)
        self.assertEqual(data.warnings, [])

    def test_all_time_includes_old_messages(self):
        snap = AccountSnapshot(accounts=self.accounts, zen_days=None)
        data = build_dashboard("all", db_path=self.db, now=self.now, snapshot=snap)
        rus = {p.provider_id: p for p in data.tokens}["rusapi"]
        self.assertEqual(rus.totals.input, 1150)
        self.assertEqual([m.model for m in rus.models], ["model-b", "model-a"])

    def test_zen_api_rows_replace_db_row(self):
        zen_days = [
            {"date": "2026-05-04", "tokens": 500, "requests": 5, "cost_usd": 0.0},
            {"date": "2026-05-09", "tokens": 700, "requests": 7, "cost_usd": 0.0},
            {"date": "2026-05-10", "tokens": 300, "requests": 3, "cost_usd": 0.0},
        ]
        snap = AccountSnapshot(accounts=self.accounts, zen_days=zen_days)
        data = build_dashboard("7d", db_path=self.db, now=self.now, snapshot=snap)
        by_id = {p.provider_id: p for p in data.tokens}
        zen = by_id["opencode"]
        self.assertEqual(zen.source, "Zen API")
        self.assertEqual(zen.totals.total, 1500)
        self.assertEqual(zen.totals.requests, 15)
        self.assertFalse(zen.breakdown)
        self.assertEqual(zen.models, [])

    def test_today_with_zen_api_excludes_earlier_days(self):
        zen_days = [
            {"date": "2026-05-09", "tokens": 700, "requests": 7, "cost_usd": 0.0},
            {"date": "2026-05-10", "tokens": 300, "requests": 3, "cost_usd": 0.0},
        ]
        snap = AccountSnapshot(accounts=self.accounts, zen_days=zen_days)
        data = build_dashboard("today", db_path=self.db, now=self.now, snapshot=snap)
        by_id = {p.provider_id: p for p in data.tokens}
        self.assertEqual(by_id["opencode"].totals.total, 300)
        # OpenRouter message was created "today" (now - 2h), rusAPI "today" message too
        self.assertEqual(by_id["openrouter"].totals.input, 7)
        self.assertEqual(by_id["rusapi"].totals.input, 100)

    def test_missing_db_produces_warning_but_keeps_accounts(self):
        snap = AccountSnapshot(accounts=self.accounts, zen_days=None)
        data = build_dashboard("7d", db_path=Path(self.tmp.name) / "nope.db", now=self.now, snapshot=snap)
        self.assertEqual(data.tokens, [])
        self.assertEqual(data.accounts, self.accounts)
        self.assertEqual(len(data.warnings), 1)

    def test_dashboard_to_dict_is_json_serializable(self):
        snap = AccountSnapshot(accounts=self.accounts, zen_days=None)
        data = build_dashboard("7d", db_path=self.db, now=self.now, snapshot=snap)
        payload = dashboard_to_dict(data)
        text = json.dumps(payload, ensure_ascii=False)
        restored = json.loads(text)
        self.assertEqual(restored["period"], "7d")
        self.assertEqual(restored["period_label"], "7 дней")
        self.assertEqual([t["provider_id"] for t in restored["tokens"]], ["rusapi", "opencode", "openrouter"])
        self.assertEqual(restored["accounts"][0]["name"], "rusAPI")

    def test_collect_accounts_offline(self):
        empty_db = Path(self.tmp.name) / "empty.db"
        snap = collect_accounts(db_path=empty_db, network=False)
        names = [a.name for a in snap.accounts]
        # No keys in an empty database: only the "online is off" note, no Gemini card.
        self.assertEqual(names, ["Онлайн-источники"])
        self.assertIsNone(snap.zen_days)


if __name__ == "__main__":
    unittest.main()
