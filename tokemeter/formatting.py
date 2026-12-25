# -*- coding: utf-8 -*-
"""Text formatting helpers (Russian locale friendly, stdlib only)."""

from __future__ import annotations

DASH = "—"


def fmt_int(value: int | None) -> str:
    if value is None:
        return DASH
    return f"{int(value):,}".replace(",", " ")


def fmt_compact(value: int | None, lang: str = "ru") -> str:
    """Compact number: ``1,5 тыс.`` in Russian, ``1.5K`` in English."""
    if value is None:
        return DASH
    n = int(value)
    sign = "-" if n < 0 else ""
    n = abs(n)
    if n < 1_000:
        return f"{sign}{n}"
    if str(lang).lower().startswith("en"):
        if n < 1_000_000:
            return f"{sign}{n / 1_000:.1f}K"
        if n < 1_000_000_000:
            return f"{sign}{n / 1_000_000:.1f}M"
        return f"{sign}{n / 1_000_000_000:.2f}B"
    if n < 1_000_000:
        return f"{sign}{n / 1_000:.1f}".replace(".", ",") + " тыс."
    if n < 1_000_000_000:
        return f"{sign}{n / 1_000_000:.1f}".replace(".", ",") + " млн"
    return f"{sign}{n / 1_000_000_000:.2f}".replace(".", ",") + " млрд"


def fmt_money(value: float | None, currency: str = "USD") -> str:
    if value is None:
        return DASH
    cur = (currency or "USD").upper()
    if cur in ("RUB", "₽"):
        s = f"{float(value):,.2f}".replace(",", " ").replace(".", ",")
        return f"{s} ₽"
    if cur in ("USD", "$"):
        return f"${float(value):,.2f}"
    s = f"{float(value):,.2f}".replace(",", " ").replace(".", ",")
    return f"{s} {cur}"


def truncate(text: str, width: int) -> str:
    if width <= 0:
        return ""
    if len(text) <= width:
        return text
    if width == 1:
        return "…"
    return text[: width - 1] + "…"


def fit(text: str, width: int, align: str = "left") -> str:
    """Pad or truncate text to exactly ``width`` characters."""
    text = truncate(str(text), width)
    if align == "right":
        return text.rjust(width)
    if align == "center":
        return text.center(width)
    return text.ljust(width)


def plural_ru(n: int, one: str, few: str, many: str) -> str:
    n = abs(int(n))
    if n % 10 == 1 and n % 100 != 11:
        return one
    if 2 <= n % 10 <= 4 and not 12 <= n % 100 <= 14:
        return few
    return many
