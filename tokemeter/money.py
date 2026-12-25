# -*- coding: utf-8 -*-
"""Currency conversion for the selected display currency.

Provider balances come in their own currencies: rusAPI reports rubles,
OpenCode Zen and OpenRouter report US dollars, and OpenCode's database stores
costs in US dollars. The dashboard converts everything to the currency picked
in the settings. The USD/RUB rate is the official CBR daily rate, cached once
a day; offline runs use the last saved rate or a conservative fallback.
"""

from __future__ import annotations

import json
import os
from datetime import date
from pathlib import Path

from .settings import config_dir

DEFAULT_USD_RUB = 90.0
CBR_URL = "https://www.cbr-xml-daily.ru/daily_json.js"
FALLBACK_URL = "https://open.er-api.com/v6/latest/USD"


def convert_money(value: float | None, from_currency: str, to_currency: str, usd_rub: float | None = None) -> float | None:
    """Convert between USD and RUB; other currencies are returned unchanged."""
    if value is None:
        return None
    src = (from_currency or "USD").upper()
    dst = (to_currency or "USD").upper()
    if src in ("$",):
        src = "USD"
    if dst in ("$",):
        dst = "USD"
    if src in ("₽",):
        src = "RUB"
    if dst in ("₽",):
        dst = "RUB"
    if src == dst:
        return float(value)
    rate = float(usd_rub or DEFAULT_USD_RUB)
    if rate <= 0:
        rate = DEFAULT_USD_RUB
    if src == "USD" and dst == "RUB":
        return float(value) * rate
    if src == "RUB" and dst == "USD":
        return float(value) / rate
    return float(value)


def _cache_path() -> Path:
    return config_dir() / "rates.json"


def _read_cache() -> dict:
    try:
        raw = json.loads(_cache_path().read_text(encoding="utf-8"))
        return raw if isinstance(raw, dict) else {}
    except Exception:
        return {}


def _write_cache(rate: float) -> None:
    try:
        path = _cache_path()
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(
            json.dumps({"date": date.today().isoformat(), "usd_rub": rate}, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
    except Exception:
        pass


def _from_cbr(payload: object) -> float | None:
    if not isinstance(payload, dict):
        return None
    usd = (payload.get("Valute") or {}).get("USD") if isinstance(payload.get("Valute"), dict) else None
    if not isinstance(usd, dict):
        return None
    try:
        value = float(str(usd.get("Value")).replace(",", "."))
    except (TypeError, ValueError):
        return None
    return value if value > 0 else None


def _from_erapi(payload: object) -> float | None:
    if not isinstance(payload, dict):
        return None
    rates = payload.get("rates")
    if not isinstance(rates, dict):
        return None
    try:
        value = float(rates.get("RUB"))
    except (TypeError, ValueError):
        return None
    return value if value > 0 else None


def get_usd_rub(network: bool = True, timeout: float = 5.0) -> float:
    """Return how many rubles one US dollar costs.

    Order: ``TOKEN_METER_USD_RUB`` override, today's cache, CBR online rate,
    the last cached rate, the fallback constant.
    """
    env = os.environ.get("TOKEN_METER_USD_RUB")
    if env:
        try:
            value = float(env.replace(",", "."))
            if value > 0:
                return value
        except ValueError:
            pass

    cache = _read_cache()
    today = date.today().isoformat()
    cached_rate: float | None = None
    try:
        if float(cache.get("usd_rub", 0)) > 0:
            cached_rate = float(cache["usd_rub"])
    except (TypeError, ValueError):
        cached_rate = None
    if cache.get("date") == today and cached_rate:
        return cached_rate

    if network:
        from .sources.http import get_json

        for url, parser in ((CBR_URL, _from_cbr), (FALLBACK_URL, _from_erapi)):
            try:
                rate = parser(get_json(url, timeout=timeout))
            except Exception:
                rate = None
            if rate:
                _write_cache(rate)
                return rate

    return cached_rate or DEFAULT_USD_RUB
