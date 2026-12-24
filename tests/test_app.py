# -*- coding: utf-8 -*-
import unittest

from tokemeter.app import MeterApp
from tokemeter.dashboard import PERIOD_CHOICES


class HandleKeyTests(unittest.TestCase):
    def setUp(self):
        self.app = MeterApp(period="7d")
        self.loads: list[bool] = []

        def fake_load(force: bool = False, now=None) -> None:
            self.loads.append(force)

        self.app.load = fake_load  # type: ignore[method-assign]

    def test_quit_keys(self):
        for key in ("q", "Q", "й", "Й", "esc"):
            self.assertEqual(self.app.handle_key(key), "quit", key)

    def test_refresh_keys(self):
        for key in ("r", "R", "к", "К"):
            self.loads.clear()
            self.assertEqual(self.app.handle_key(key), "redraw", key)
            self.assertEqual(self.loads, [True], key)

    def test_digit_keys_switch_period(self):
        self.assertEqual(self.app.handle_key("1"), "redraw")
        self.assertEqual(self.app.period, "today")
        self.assertEqual(self.loads, [False])
        # same period again: no reload
        self.assertEqual(self.app.handle_key("1"), "redraw")
        self.assertEqual(self.loads, [False])
        self.assertEqual(self.app.handle_key("4"), "redraw")
        self.assertEqual(self.app.period, "all")

    def test_arrows_cycle_periods(self):
        self.app.handle_key("right")
        self.assertEqual(self.app.period, "30d")
        self.app.handle_key("left")
        self.assertEqual(self.app.period, "7d")
        self.app.handle_key("left")
        self.assertEqual(self.app.period, "today")
        self.app.handle_key("left")
        self.assertEqual(self.app.period, PERIOD_CHOICES[-1])
        self.app.handle_key("tab")
        self.assertEqual(self.app.period, "today")

    def test_unknown_and_none(self):
        self.assertEqual(self.app.handle_key(None), "idle")
        self.assertEqual(self.app.handle_key("x"), "idle")
        self.assertEqual(self.loads, [])
        self.assertEqual(self.app.period, "7d")


if __name__ == "__main__":
    unittest.main()
