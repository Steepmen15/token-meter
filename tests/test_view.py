# -*- coding: utf-8 -*-
import json
import unittest
from datetime import datetime

from tokemeter.model import (
    AccountInfo,
    AccountLine,
    DashboardData,
    ModelUsage,
    ProviderTokens,
    TokenTotals,
)
from tokemeter.settings import Settings
from tokemeter.view import build_view


def sample_data() -> DashboardData:
    rusapi = ProviderTokens(
        provider_id="rusapi",
        name="rusAPI",
        source="OpenCode DB",
        totals=TokenTotals(
            requests=3, input=1500, output=300, reasoning=50, cache_read=4000, cache_write=100, cost=0.5
        ),
        models=[
            ModelUsage("provider/model-a", TokenTotals(requests=2, input=1400, output=280, cost=0.4)),
            ModelUsage("provider/model-b", TokenTotals(requests=1, input=100, output=20, cost=0.1)),
        ],
    )
    zen = ProviderTokens(
        provider_id="opencode",
        name="OpenCode Zen",
        source="Zen API",
        totals=TokenTotals(requests=7, total_override=1_234_567, cost=0.0),
        models=[],
        breakdown=False,
    )
    openrouter = ProviderTokens(
        provider_id="openrouter",
        name="OpenRouter",
        source="OpenCode DB",
        totals=TokenTotals(requests=1, input=10, output=2),
        models=[ModelUsage("or-model", TokenTotals(requests=1, input=10, output=2))],
        note="токены — только вызовы через OpenCode",
    )
    accounts = [
        AccountInfo(
            provider_id="rusapi",
            name="rusAPI",
            lines=[
                AccountLine("Баланс", "2 617,52 ₽", "good"),
                AccountLine("Потрачено", "256,78 ₽"),
                AccountLine("Аккаунт", "gl***@gmail.com", "dim"),
            ],
            remaining="2 617,52 ₽",
        ),
        AccountInfo(
            provider_id="google",
            name="Google Gemini",
            ok=False,
            error="нет ключа",
        ),
        AccountInfo(
            provider_id="openrouter",
            name="OpenRouter",
            lines=[],
            remaining="$0.00",
        ),
    ]
    # A Zen budget with a scheduled reset: shown as the reset countdown.
    accounts.insert(
        1,
        AccountInfo(
            provider_id="opencode",
            name="OpenCode Zen",
            lines=[],
            remaining="0,00 ₽",
            reset="5 д 2 ч",
        ),
    )
    return DashboardData(
        period="30d",
        generated_at=datetime(2026, 12, 25, 15, 23, 41),
        tokens=[rusapi, zen, openrouter],
        accounts=accounts,
        warnings=["База OpenCode не найдена"],
        db_path="opencode.db",
        settings=Settings("ru", "USD", "both"),
        connected=["rusapi", "openrouter", "opencode", "google"],
        catalog=[
            ("openrouter", "OpenRouter"),
            ("google", "Google"),
            ("opencode", "OpenCode"),
            ("deepseek", "DeepSeek"),
            ("anthropic", "Anthropic"),
        ],
    )


class ViewTests(unittest.TestCase):
    def test_view_is_json_serializable(self):
        view = build_view(sample_data())
        restored = json.loads(json.dumps(view, ensure_ascii=False))
        self.assertEqual(restored["language"], "ru")
        self.assertEqual(restored["heading"], "ТОКЕНЫ ЗА ПЕРИОД · 30 ДНЕЙ")
        self.assertIn("25.12 15:23:41", restored["updated"])

    def test_russian_both_mode(self):
        view = build_view(sample_data(), usd_rub=82.0)
        self.assertEqual(view["currency"], "USD")
        self.assertEqual(view["display"], "both")
        totals = view["totals"]
        self.assertEqual(totals["tokens_word"], "токенов")
        self.assertEqual(totals["requests"], "11")
        self.assertEqual(totals["cost"], "$0.50")
        keys = [item["key"] for item in totals["breakdown"]]
        self.assertEqual(keys, ["input", "output", "reasoning", "cache_read", "cache_write"])
        self.assertIn("OpenCode Zen", totals["without"])

        providers = view["providers"]
        self.assertEqual(providers["heading"], "ПРОВАЙДЕРЫ")
        self.assertEqual([c["key"] for c in providers["columns"]],
                         ["total", "requests", "input", "output", "cache_read", "cache_write", "cost"])
        by_id = {row["id"]: row for row in providers["rows"]}
        # Aggregated Zen figures have no per-type breakdown.
        self.assertIsNone(by_id["opencode"]["input"])
        self.assertIsNone(by_id["opencode"]["cost"])
        self.assertEqual(by_id["rusapi"]["cost"], "$0.50")
        self.assertIsNone(by_id["openrouter"]["cost"])

    def test_english_money_mode_in_rubles(self):
        data = sample_data()
        data.settings = Settings("en", "RUB", "money")
        view = build_view(data, usd_rub=82.0)
        self.assertEqual(view["language"], "en")
        self.assertEqual(view["display"], "money")
        self.assertEqual(view["heading"], "COST FOR THE PERIOD · 30 DAYS")
        self.assertEqual(view["totals"]["cost"], "41,00 ₽")
        self.assertIsNone(view["totals"]["tokens"])
        self.assertIsNone(view["totals"]["requests"])
        self.assertEqual(view["totals"]["breakdown"], [])
        self.assertEqual([c["key"] for c in view["providers"]["columns"]], ["cost"])
        self.assertEqual(view["providers"]["rows"][0]["cost"], "41,00 ₽")
        self.assertEqual(view["providers"]["rows"][1]["cost"], "0,00 ₽")
        self.assertIn("1 $ = 82,00 ₽", view["accounts"]["rate"])
        self.assertIn("CBR", view["accounts"]["rate"])
        # Models table keeps only the cost column in money mode.
        self.assertEqual([c["key"] for c in view["models"]["columns"]], ["cost"])
        self.assertEqual(view["models"]["groups"][0]["rows"][0]["cost"], "32,80 ₽")

    def test_tokens_mode_hides_money(self):
        data = sample_data()
        data.settings = Settings("ru", "RUB", "tokens")
        view = build_view(data, usd_rub=82.0)
        self.assertEqual(view["heading"], "ТОКЕНЫ ЗА ПЕРИОД · 30 ДНЕЙ")
        self.assertIsNone(view["totals"]["cost"])
        self.assertNotIn("cost", [c["key"] for c in view["providers"]["columns"]])
        for row in view["providers"]["rows"]:
            self.assertIsNone(row["cost"])
        self.assertEqual([c["key"] for c in view["models"]["columns"]], ["total", "requests"])

    def test_accounts_cards_and_tones(self):
        view = build_view(sample_data())
        acc = view["accounts"]
        self.assertEqual(acc["heading"], "АККАУНТЫ И БАЛАНСЫ")
        self.assertEqual(
            [item["id"] for item in acc["items"]], ["rusapi", "opencode", "google", "openrouter"]
        )
        rusapi = acc["items"][0]
        self.assertTrue(rusapi["ok"])
        self.assertEqual(rusapi["lines"][0], {"label": "Баланс", "value": "2 617,52 ₽", "tone": "good"})
        self.assertEqual(rusapi["lines"][2]["tone"], "dim")

        failed = acc["items"][2]
        self.assertFalse(failed["ok"])
        self.assertEqual(failed["error"], "нет ключа")
        self.assertEqual(failed["lines"][0]["tone"], "warn")
        self.assertEqual(failed["lines"][0]["value"], "нет ключа")

        empty = acc["items"][3]
        self.assertTrue(empty["ok"])
        self.assertEqual(empty["lines"][0]["tone"], "dim")

    def test_notes_models_and_warnings(self):
        view = build_view(sample_data())
        self.assertTrue(any("OpenCode Zen" in note for note in view["notes"]))
        self.assertTrue(any("OpenRouter" in note and "OpenCode" in note for note in view["notes"]))
        models = view["models"]
        self.assertEqual(models["heading"], "МОДЕЛИ")
        self.assertEqual([c["key"] for c in models["columns"]], ["total", "requests", "cost"])
        self.assertEqual([g["id"] for g in models["groups"]], ["rusapi", "openrouter"])
        self.assertEqual(models["groups"][0]["rows"][0]["model"], "provider/model-a")
        self.assertEqual(models["groups"][0]["rows"][0]["cost"], "$0.40")
        self.assertEqual(view["warnings"], ["База OpenCode не найдена"])

    def test_empty_period(self):
        data = sample_data()
        data.tokens = []
        view = build_view(data)
        self.assertIsNone(view["totals"])
        self.assertEqual(view["providers"]["rows"], [])
        self.assertEqual(view["models"]["groups"], [])
        self.assertTrue(view["empty_text"])

    def test_language_switch_changes_labels(self):
        data = sample_data()
        data.settings = Settings("en", "USD", "both")
        view = build_view(data)
        self.assertEqual(view["heading"], "TOKENS FOR THE PERIOD · 30 DAYS")
        self.assertEqual(view["providers"]["heading"], "PROVIDERS")
        self.assertEqual(view["providers"]["name_title"], "PROVIDER")
        self.assertEqual(view["models"]["name_title"], "MODEL")
        self.assertEqual(view["accounts"]["heading"], "ACCOUNTS AND BALANCES")
        self.assertEqual(view["totals"]["tokens_word"], "tokens")

    def test_all_providers_tab_lists_every_provider(self):
        data = sample_data()
        # deepseek only appears in the history; anthropic is catalog-only.
        data.tokens.append(
            ProviderTokens(
                provider_id="deepseek",
                name="DeepSeek",
                source="OpenCode DB",
                totals=TokenTotals(requests=1, input=5, output=1),
            )
        )
        view = build_view(data, usd_rub=82.0)
        tab = view["all_providers"]
        self.assertEqual(tab["heading"], "ВСЕ ПРОВАЙДЕРЫ")
        self.assertEqual(tab["count"], "Подключено: 4 из 6")
        self.assertEqual([c["key"] for c in tab["columns"]], ["name", "status", "remaining", "reset"])
        rows = tab["rows"]
        # Connected first (alphabetically), then history-only, then catalog-only.
        self.assertEqual(
            [(r["id"], r["status_key"]) for r in rows],
            [
                ("google", "connected"),
                ("opencode", "connected"),
                ("openrouter", "connected"),
                ("rusapi", "connected"),
                ("deepseek", "history"),
                ("anthropic", "catalog"),
            ],
        )
        by_id = {r["id"]: r for r in rows}
        # Connected display names win over raw catalog names.
        self.assertEqual(by_id["google"]["name"], "Google Gemini")
        self.assertEqual(by_id["opencode"]["name"], "OpenCode Zen")
        self.assertEqual(by_id["rusapi"]["remaining"], "2 617,52 ₽")
        self.assertEqual(by_id["rusapi"]["remaining_tone"], "normal")
        self.assertEqual(by_id["rusapi"]["reset"], "—")
        self.assertEqual(by_id["opencode"]["reset"], "5 д 2 ч")
        self.assertEqual(by_id["opencode"]["reset_tone"], "normal")
        self.assertEqual(by_id["openrouter"]["remaining"], "$0.00")
        # Connected provider whose API does not expose a remainder.
        self.assertEqual(by_id["google"]["remaining"], "нет данных")
        self.assertEqual(by_id["google"]["remaining_tone"], "dim")
        # Not connected -> dashes, both columns.
        self.assertEqual(by_id["deepseek"]["remaining"], "—")
        self.assertEqual(by_id["deepseek"]["reset"], "—")
        self.assertEqual(by_id["anthropic"]["status"], "не подключён")
        self.assertIn("баланс", tab["note"])

    def test_all_providers_tab_in_english_and_failed_account(self):
        data = sample_data()
        data.settings = Settings("en", "USD", "both")
        view = build_view(data)
        tab = view["all_providers"]
        self.assertEqual(tab["heading"], "ALL PROVIDERS")
        self.assertEqual(tab["count"], "Connected: 4 of 6")
        by_id = {r["id"]: r for r in tab["rows"]}
        # Google's account check failed in the sample -> no data, not a crash.
        self.assertEqual(by_id["google"]["remaining"], "no data")
        self.assertEqual(by_id["google"]["status"], "connected")
        self.assertEqual(by_id["anthropic"]["status"], "not connected")
        self.assertEqual([c["title"] for c in tab["columns"]], ["PROVIDER", "STATUS", "REMAINING", "RESETS IN"])

    def test_all_providers_tab_falls_back_to_builtin_catalog(self):
        data = sample_data()
        data.catalog = []
        data.connected = []
        data.accounts = []
        tab = build_view(data)["all_providers"]
        ids = {r["id"] for r in tab["rows"]}
        self.assertIn("openai", ids)
        self.assertIn("anthropic", ids)
        self.assertTrue(all(r["status_key"] in ("history", "catalog") for r in tab["rows"]))
        self.assertEqual(tab["count"], "Подключено: 0 из {}".format(len(tab["rows"])))

    def test_dashboard_to_dict_includes_view(self):
        from tokemeter.dashboard import dashboard_to_dict

        payload = dashboard_to_dict(sample_data())
        self.assertIn("view", payload)
        self.assertEqual(payload["view"]["heading"], payload["view"]["heading"].upper())
        self.assertEqual(len(payload["view"]["providers"]["rows"]), len(payload["tokens"]))


if __name__ == "__main__":
    unittest.main()
