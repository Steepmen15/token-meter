# -*- coding: utf-8 -*-
import os
import tempfile
import unittest
from datetime import datetime
from pathlib import Path
from unittest import mock

from tokemeter.dashboard import AccountSnapshot, build_dashboard, collect_accounts, dashboard_to_dict
from tokemeter.money import convert_money, get_usd_rub
from tokemeter.settings import (
    Settings,
    apply_overrides,
    load_settings,
    save_settings,
    settings_complete,
    settings_path,
)
from tokemeter.ui.render import render_dashboard, strip_ansi
from tokemeter.ui.setup import SettingsMenu, SetupWizard, render_settings_menu, render_wizard
from tokemeter.ui.theme import Theme

from tests.helpers import create_db, make_message
from tests.test_render import sample_data

PLAIN = Theme(False)


class SettingsFileTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.env = mock.patch.dict(os.environ, {"TOKEN_METER_CONFIG": self.tmp.name})
        self.env.start()

    def tearDown(self):
        self.env.stop()
        self.tmp.cleanup()

    def test_defaults_when_file_missing(self):
        self.assertEqual(load_settings(), Settings("ru", "USD", "both"))
        self.assertFalse(settings_complete())

    def test_save_and_load_roundtrip(self):
        path = save_settings(Settings("en", "RUB", "money"))
        self.assertEqual(path, Path(self.tmp.name) / "config.json")
        self.assertTrue(settings_complete())
        self.assertEqual(load_settings(), Settings("en", "RUB", "money"))

    def test_broken_file_falls_back_to_defaults(self):
        settings_path().write_text("{not json", encoding="utf-8")
        self.assertEqual(load_settings(), Settings())
        self.assertFalse(settings_complete())

    def test_unknown_values_are_normalized(self):
        self.assertEqual(Settings("de", "eur", "everything").normalized(), Settings())

    def test_apply_overrides_accepts_russian_aliases(self):
        updated = apply_overrides(Settings(), ["language=английский", "currency=рубли", "display=только токены"])
        self.assertEqual(updated, Settings("en", "RUB", "tokens"))
        with self.assertRaises(ValueError):
            apply_overrides(Settings(), ["colour=red"])
        with self.assertRaises(ValueError):
            apply_overrides(Settings(), ["language"])
        with self.assertRaises(ValueError):
            apply_overrides(Settings(), ["currency=eur"])


class MoneyTests(unittest.TestCase):
    def test_convert_between_usd_and_rub(self):
        self.assertEqual(convert_money(2, "USD", "RUB", 80), 160)
        self.assertEqual(convert_money(160, "RUB", "USD", 80), 2)
        self.assertEqual(convert_money(5, "USD", "USD", 80), 5)
        self.assertIsNone(convert_money(None, "USD", "RUB", 80))

    def test_env_override_wins(self):
        with mock.patch.dict(os.environ, {"TOKEN_METER_USD_RUB": "77.5"}):
            self.assertEqual(get_usd_rub(network=False), 77.5)

    def test_cache_is_used_offline(self):
        with tempfile.TemporaryDirectory() as tmp, mock.patch.dict(os.environ, {"TOKEN_METER_CONFIG": tmp}):
            os.environ.pop("TOKEN_METER_USD_RUB", None)
            path = Path(tmp) / "rates.json"
            path.write_text('{"date": "2000-01-01", "usd_rub": 71.25}', encoding="utf-8")
            self.assertEqual(get_usd_rub(network=False), 71.25)


class WizardTests(unittest.TestCase):
    def test_full_sequence_language_currency_display(self):
        wizard = SetupWizard()
        self.assertEqual(wizard.handle_key("2"), "redraw")  # English
        self.assertEqual(wizard.values["language"], "en")
        self.assertEqual(wizard.handle_key("2"), "redraw")  # rubles
        self.assertEqual(wizard.values["currency"], "RUB")
        self.assertEqual(wizard.handle_key("3"), "done")  # currency only
        self.assertEqual(wizard.settings, Settings("en", "RUB", "money"))
        self.assertTrue(wizard.finished)

    def test_backspace_goes_back_and_last_option_ignored(self):
        wizard = SetupWizard()
        self.assertEqual(wizard.handle_key("3"), "idle")  # only 2 languages
        self.assertEqual(wizard.handle_key("1"), "redraw")
        self.assertEqual(wizard.handle_key("backspace"), "redraw")
        self.assertEqual(wizard.step, 0)
        self.assertEqual(wizard.handle_key("backspace"), "idle")

    def test_first_run_cannot_be_cancelled(self):
        wizard = SetupWizard()
        self.assertEqual(wizard.handle_key("esc"), "idle")
        self.assertFalse(wizard.finished)
        cancelable = SetupWizard(allow_cancel=True)
        self.assertEqual(cancelable.handle_key("esc"), "cancel")
        self.assertTrue(cancelable.cancelled)

    def test_wizard_renders_in_both_languages(self):
        wizard = SetupWizard()
        ru = "\n".join(strip_ansi(line) for line in render_wizard(wizard, PLAIN, width=90, height=30))
        self.assertIn("Выберите язык", ru)
        self.assertIn("Choose interface language", ru)
        wizard.handle_key("2")
        en = "\n".join(strip_ansi(line) for line in render_wizard(wizard, PLAIN, width=90, height=30))
        self.assertIn("Which currency", en)
        self.assertIn("US dollars", en)
        self.assertIn("Russian rubles", en)


class SettingsMenuTests(unittest.TestCase):
    def test_arrows_change_values_and_save(self):
        menu = SettingsMenu(Settings("ru", "USD", "both"))
        self.assertEqual(menu.handle_key("down"), "redraw")  # currency row
        self.assertEqual(menu.handle_key("right"), "redraw")
        self.assertEqual(menu.values["currency"], "RUB")
        self.assertEqual(menu.handle_key("down"), "redraw")  # display row
        self.assertEqual(menu.handle_key("left"), "redraw")  # wraps to money
        self.assertEqual(menu.values["display"], "money")
        self.assertEqual(menu.handle_key("s"), "save")
        self.assertEqual(menu.settings, Settings("ru", "RUB", "money"))

    def test_cancel_keeps_original(self):
        menu = SettingsMenu(Settings("ru", "USD", "both"))
        menu.handle_key("down")
        menu.handle_key("right")
        self.assertEqual(menu.handle_key("esc"), "cancel")
        self.assertTrue(menu.cancelled)
        self.assertEqual(menu.original, Settings("ru", "USD", "both"))

    def test_menu_renders_current_values(self):
        menu = SettingsMenu(Settings("en", "RUB", "tokens"))
        text = "\n".join(strip_ansi(line) for line in render_settings_menu(menu, PLAIN, width=96, height=24))
        self.assertIn("SETTINGS", text)
        self.assertIn("Russian rubles", text)
        self.assertIn("Tokens only", text)
        self.assertIn("save", text)


class LocalizedDashboardTests(unittest.TestCase):
    def test_english_currency_and_conversion(self):
        data = sample_data()
        data.settings = Settings("en", "RUB", "both")
        data.usd_rub = 100.0
        text = "\n".join(strip_ansi(line) for line in render_dashboard(data, PLAIN, width=118, height=80))
        self.assertIn("AI token usage and provider balances", text)
        self.assertIn("TOKENS FOR THE PERIOD · 7 DAYS", text)
        self.assertIn("ACCOUNTS AND BALANCES", text)
        self.assertIn("1 $ = 100,00 ₽", text)
        # 0.5 USD of total cost becomes 50.00 RUB.
        self.assertIn("50,00 ₽", text)
        self.assertIn("Q — quit", text)
        self.assertNotIn("выход", text)

    def test_tokens_only_hides_cost_columns(self):
        data = sample_data()
        data.settings = Settings("ru", "USD", "tokens")
        text = "\n".join(strip_ansi(line) for line in render_dashboard(data, PLAIN, width=118, height=80))
        self.assertNotIn("СТОИМОСТЬ", text)
        self.assertNotIn("$0.50", text)
        self.assertIn("ТОКЕНЫ", text)
        self.assertIn("Итого", text)

    def test_money_only_hides_token_columns(self):
        data = sample_data()
        data.settings = Settings("ru", "USD", "money")
        text = "\n".join(strip_ansi(line) for line in render_dashboard(data, PLAIN, width=118, height=80))
        self.assertIn("СТОИМОСТЬ ЗА ПЕРИОД · 7 ДНЕЙ", text)
        self.assertIn("СТОИМОСТЬ", text)
        self.assertIn("$0.50", text)
        self.assertNotIn("ЗАПРОСОВ", text)
        self.assertNotIn("ВХОД", text)

    def test_all_languages_and_modes_fit(self):
        for lang in ("ru", "en"):
            for display in ("both", "tokens", "money"):
                data = sample_data()
                data.settings = Settings(lang, "RUB", display)
                data.usd_rub = 82.05
                for width in (56, 72, 96, 118, 150):
                    for height in (12, 20, 34, 60):
                        lines = render_dashboard(data, PLAIN, width=width, height=height)
                        self.assertLessEqual(len(lines), height, (lang, display, width, height))
                        for line in lines:
                            self.assertLessEqual(len(line), width - 1, (lang, display, width, height, line))

    def test_build_dashboard_uses_language_for_notes_and_json(self):
        tmp = tempfile.TemporaryDirectory()
        try:
            now = datetime(2026, 5, 10, 12, 0, 0)
            db = create_db(
                Path(tmp.name) / "opencode.db",
                [("assistant", make_message("openrouter", "m", now, input=5, output=5))],
            )
            snap = AccountSnapshot(accounts=[], zen_days=None)
            data = build_dashboard(
                "7d", db_path=db, now=now, snapshot=snap, settings=Settings("en", "USD", "both")
            )
            self.assertIn("management key", data.tokens[0].note)
            payload = dashboard_to_dict(data)
            self.assertEqual(payload["period_label"], "7 days")
            self.assertEqual(payload["language"], "en")
        finally:
            tmp.cleanup()

    def test_collect_accounts_offline_localized(self):
        with tempfile.TemporaryDirectory() as tmp:
            snap = collect_accounts(
                db_path=Path(tmp) / "none.db", network=False, settings=Settings("en", "USD", "both")
            )
            self.assertEqual(snap.accounts[0].name, "Online sources")
            self.assertEqual(snap.accounts[0].lines[0].value, "disabled by --no-network")


if __name__ == "__main__":
    unittest.main()
