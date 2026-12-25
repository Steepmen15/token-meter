# -*- coding: utf-8 -*-
import contextlib
import io
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from tokemeter.cli import main


class CliSettingsTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.env = mock.patch.dict(os.environ, {"TOKEN_METER_CONFIG": self.tmp.name})
        self.env.start()
        os.environ.pop("TOKEN_METER_USD_RUB", None)

    def tearDown(self):
        self.env.stop()
        self.tmp.cleanup()

    def run_cli(self, *argv):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = main(list(argv))
        return code, out.getvalue(), err.getvalue()

    def test_needs_setup_before_and_after_saving(self):
        self.assertEqual(self.run_cli("--needs-setup")[0], 1)
        code, out, _ = self.run_cli("--set", "language=ru", "currency=RUB", "display=tokens")
        self.assertEqual(code, 0)
        self.assertIn("config.json", out)
        self.assertEqual(self.run_cli("--needs-setup")[0], 0)

    def test_show_settings_defaults(self):
        code, out, _ = self.run_cli("--show-settings")
        self.assertEqual(code, 0)
        payload = json.loads(out)
        self.assertEqual(payload["language"], "ru")
        self.assertEqual(payload["currency"], "USD")
        self.assertEqual(payload["display"], "both")
        self.assertFalse(payload["complete"])
        self.assertTrue(payload["path"].endswith("config.json"))

    def test_set_then_show_settings(self):
        code, _, _ = self.run_cli("--set", "language=en", "currency=RUB", "display=money")
        self.assertEqual(code, 0)
        payload = json.loads(self.run_cli("--show-settings")[1])
        self.assertEqual((payload["language"], payload["currency"], payload["display"]), ("en", "RUB", "money"))
        self.assertTrue(payload["complete"])

    def test_bad_setting_is_reported_and_not_saved(self):
        code, _, err = self.run_cli("--set", "colour=red")
        self.assertEqual(code, 2)
        self.assertIn("Unknown setting", err)
        self.assertFalse((Path(self.tmp.name) / "config.json").exists())
        code, _, err = self.run_cli("--set", "currency=eur")
        self.assertEqual(code, 2)
        self.assertIn("Unknown currency", err)

    def test_json_output_uses_saved_language_and_currency(self):
        self.run_cli("--set", "language=en", "currency=RUB", "display=both")
        code, out, _ = self.run_cli("--json", "--no-network", "--db", str(Path(self.tmp.name) / "none.db"))
        self.assertEqual(code, 0)
        payload = json.loads(out)
        self.assertEqual(payload["language"], "en")
        self.assertEqual(payload["currency"], "RUB")
        self.assertEqual(payload["display"], "both")
        self.assertEqual(payload["period_label"], "7 days")
        self.assertEqual(payload["usd_rub"], 90.0)
        # The missing database is reported in English.
        self.assertTrue(any("not found" in warning for warning in payload["warnings"]))

    def test_once_respects_display_mode(self):
        self.run_cli("--set", "language=en", "currency=USD", "display=tokens")
        code, out, _ = self.run_cli("--once", "--no-color", "--no-network", "--width", "110", "--height", "40")
        self.assertEqual(code, 0)
        self.assertIn("TOKENS FOR THE PERIOD", out)
        self.assertNotIn("COST", out)
        self.run_cli("--set", "display=money")
        code, out, _ = self.run_cli("--once", "--no-color", "--no-network", "--width", "110", "--height", "40")
        self.assertEqual(code, 0)
        self.assertIn("COST FOR THE PERIOD", out)
        self.assertNotIn("TOKENS FOR THE PERIOD", out)


class CliSetupTests(unittest.TestCase):
    def test_setup_without_tty_explains_and_exits(self):
        with tempfile.TemporaryDirectory() as tmp, mock.patch.dict(os.environ, {"TOKEN_METER_CONFIG": tmp}):
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                code = main(["--setup"])
            self.assertEqual(code, 2)
            self.assertIn("терминал", out.getvalue())


if __name__ == "__main__":
    unittest.main()
