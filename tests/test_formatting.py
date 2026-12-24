# -*- coding: utf-8 -*-
import unittest

from tokemeter.formatting import fit, fmt_compact, fmt_int, fmt_money, plural_ru, truncate


class FormattingTests(unittest.TestCase):
    def test_fmt_int(self):
        self.assertEqual(fmt_int(0), "0")
        self.assertEqual(fmt_int(1234567), "1 234 567")
        self.assertEqual(fmt_int(None), "—")

    def test_fmt_compact(self):
        self.assertEqual(fmt_compact(0), "0")
        self.assertEqual(fmt_compact(999), "999")
        self.assertEqual(fmt_compact(1500), "1,5 тыс.")
        self.assertEqual(fmt_compact(43_300_000), "43,3 млн")
        self.assertEqual(fmt_compact(2_500_000_000), "2,50 млрд")
        self.assertEqual(fmt_compact(None), "—")

    def test_fmt_money(self):
        self.assertEqual(fmt_money(3.9), "$3.90")
        self.assertEqual(fmt_money(2617.5215, "RUB"), "2 617,52 ₽")
        self.assertEqual(fmt_money(None), "—")

    def test_plural_ru(self):
        forms = ("запрос", "запроса", "запросов")
        self.assertEqual(plural_ru(1, *forms), "запрос")
        self.assertEqual(plural_ru(2, *forms), "запроса")
        self.assertEqual(plural_ru(5, *forms), "запросов")
        self.assertEqual(plural_ru(11, *forms), "запросов")
        self.assertEqual(plural_ru(21, *forms), "запрос")
        self.assertEqual(plural_ru(22, *forms), "запроса")

    def test_truncate_and_fit(self):
        self.assertEqual(truncate("abcdef", 4), "abc…")
        self.assertEqual(truncate("abc", 10), "abc")
        self.assertEqual(fit("abc", 5), "abc  ")
        self.assertEqual(fit("abc", 5, "right"), "  abc")
        self.assertEqual(fit("abc", 5, "center"), " abc ")


if __name__ == "__main__":
    unittest.main()
