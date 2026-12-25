# -*- coding: utf-8 -*-
import unittest
from datetime import datetime, timezone

from tokemeter.sources.opencode_zen import (
    _parse_days,
    format_reset_in,
    mask_email,
    summarize_budgets,
    zen_tokens_for_period,
)


class MaskEmailTests(unittest.TestCase):
    def test_masks_local_part(self):
        self.assertEqual(mask_email("someone@example.com"), "so***@example.com")
        self.assertEqual(mask_email("ab@example.org"), "a***@example.org")
        self.assertEqual(mask_email("a@example.org"), "a***@example.org")
        self.assertEqual(mask_email("@example.org"), "***@example.org")

    def test_non_email_is_returned_as_is(self):
        self.assertEqual(mask_email("not-an-email"), "not-an-email")
        self.assertEqual(mask_email(None), "")


class ZenUsageTests(unittest.TestCase):
    def test_parse_days_sorts_and_converts_costs(self):
        payload = [
            {"date": "2026-05-10", "totalTokens": "300", "totalRequests": 3, "totalCostMicroCents": "100000000"},
            {"date": "2026-05-09", "totalTokens": 700, "totalRequests": 7, "totalCostMicroCents": "0"},
            {"date": "broken"},
            "garbage",
        ]
        days = _parse_days(payload)
        self.assertEqual([d["date"] for d in days], ["2026-05-09", "2026-05-10"])
        self.assertEqual(days[0]["tokens"], 700)
        self.assertEqual(days[1]["tokens"], 300)
        self.assertAlmostEqual(days[1]["cost_usd"], 1.0)

    def test_zen_tokens_for_period_filters_by_date(self):
        days = [
            {"date": "2026-05-04", "tokens": 500, "requests": 5, "cost_usd": 0.0},
            {"date": "2026-05-09", "tokens": 700, "requests": 7, "cost_usd": 0.0},
            {"date": "2026-05-10", "tokens": 300, "requests": 3, "cost_usd": 0.0},
        ]
        row = zen_tokens_for_period(days, "2026-05-09")
        self.assertEqual(row.provider_id, "opencode")
        self.assertEqual(row.source, "Zen API")
        self.assertFalse(row.breakdown)
        self.assertEqual(row.totals.total, 1000)
        self.assertEqual(row.totals.requests, 10)
        self.assertEqual(row.models, [])

        empty = zen_tokens_for_period(days, "2026-06-01")
        self.assertEqual(empty.totals.total, 0)
        self.assertEqual(empty.totals.requests, 0)


class ZenBudgetTests(unittest.TestCase):
    NOW = datetime(2026, 12, 25, 12, 0, 0, tzinfo=timezone.utc)

    def test_picks_budget_with_smallest_remainder_and_resets_at(self):
        payload = [
            {"coverage": "all", "per": "month", "limitDollars": 50, "spentDollars": 10, "resetsAt": "2027-01-01T00:00:00Z"},
            {"coverage": "all", "per": "month", "limitDollars": 10, "spentDollars": 9, "resetsAt": "2027-01-01T03:30:00Z"},
            "garbage",
            {"coverage": "all", "limitDollars": None},
        ]
        summary = summarize_budgets(payload, "ru", now=self.NOW)
        self.assertIsNotNone(summary)
        self.assertEqual(summary["limit_usd"], 10.0)
        self.assertEqual(summary["spent_usd"], 9.0)
        self.assertEqual(summary["remaining_usd"], 1.0)
        self.assertEqual(summary["reset_at"], datetime(2027, 1, 1, 3, 30, tzinfo=timezone.utc))
        # 25.12 12:00 -> 01.01 03:30 = 6 days 15 hours 30 minutes
        self.assertEqual(summary["reset_text"], "6 д 15 ч")
        self.assertEqual(summary["date_text"], "01.01 03:30")

    def test_missing_resets_at_means_start_of_next_month_utc(self):
        payload = [{"limitDollars": 20, "spentDollars": 5}]
        summary = summarize_budgets(payload, "en", now=self.NOW)
        self.assertEqual(summary["reset_at"], datetime(2027, 1, 1, 0, 0, tzinfo=timezone.utc))
        self.assertEqual(summary["remaining_usd"], 15.0)
        self.assertEqual(summary["reset_text"], "6d 12h")

    def test_december_rolls_over_to_next_year(self):
        payload = [{"limitDollars": 5, "spentDollars": 5}]
        summary = summarize_budgets(payload, "ru", now=datetime(2026, 12, 31, 23, 59, 30, tzinfo=timezone.utc))
        self.assertEqual(summary["reset_at"], datetime(2027, 1, 1, 0, 0, tzinfo=timezone.utc))
        self.assertEqual(summary["reset_text"], "меньше минуты")
        self.assertEqual(summary["remaining_usd"], 0.0)

    def test_no_budgets_returns_none(self):
        self.assertIsNone(summarize_budgets([], "ru", now=self.NOW))
        self.assertIsNone(summarize_budgets(None, "ru", now=self.NOW))
        self.assertIsNone(summarize_budgets({"unexpected": True}, "ru", now=self.NOW))

    def test_reset_text_units(self):
        self.assertEqual(format_reset_in(-60, "ru"), "меньше минуты")
        self.assertEqual(format_reset_in(59, "ru"), "меньше минуты")
        self.assertEqual(format_reset_in(25 * 60, "ru"), "25 мин")
        self.assertEqual(format_reset_in(3 * 3600 + 5 * 60, "en"), "3h 5m")
        self.assertEqual(format_reset_in(26 * 3600, "en"), "1d 2h")
        self.assertEqual(format_reset_in(3600, "ru"), "1 ч 0 мин")


if __name__ == "__main__":
    unittest.main()
