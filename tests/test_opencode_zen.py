# -*- coding: utf-8 -*-
import unittest

from tokemeter.sources.opencode_zen import _parse_days, mask_email, zen_tokens_for_period


class MaskEmailTests(unittest.TestCase):
    def test_masks_local_part(self):
        self.assertEqual(mask_email("glebb15000@gmail.com"), "gl***@gmail.com")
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


if __name__ == "__main__":
    unittest.main()
