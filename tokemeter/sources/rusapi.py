# -*- coding: utf-8 -*-
"""rusAPI balance (GET {baseURL}/balance, OpenAI-compatible reseller)."""

from __future__ import annotations

from ..formatting import fmt_money
from ..i18n import t
from ..model import AccountInfo, AccountLine
from ..money import DEFAULT_USD_RUB, convert_money
from ..settings import Settings
from .http import HttpError, get_json


def fetch_rusapi(
    base_url: str | None,
    api_key: str | None,
    timeout: float = 10.0,
    settings: Settings | None = None,
    usd_rub: float | None = None,
) -> AccountInfo:
    settings = (settings or Settings()).normalized()
    lang, target = settings.language, settings.currency
    rate = usd_rub or DEFAULT_USD_RUB
    info = AccountInfo(provider_id="rusapi", name="rusAPI", url="https://rusapix.ru")
    if not api_key or not base_url:
        info.ok = False
        info.error = t(lang, "rus.err_nokey")
        return info

    url = base_url.rstrip("/") + "/balance"
    try:
        payload = get_json(url, headers={"Authorization": "Bearer " + api_key}, timeout=timeout, lang=lang)
    except HttpError as exc:
        info.ok = False
        info.error = str(exc)
        return info
    if not isinstance(payload, dict):
        info.ok = False
        info.error = t(lang, "rus.err_bad")
        return info

    currency = str(payload.get("currency") or "RUB").upper()

    def number(name: str) -> float | None:
        value = payload.get(name)
        if value is None:
            return None
        try:
            return float(value)
        except (TypeError, ValueError):
            return None

    def money(value: float | None) -> str:
        return fmt_money(convert_money(value, currency, target, rate), target)

    balance = number("balance_rub")
    spent = number("spent_rub")
    granted = number("granted_rub")
    status = payload.get("status")

    info.lines.append(
        AccountLine(
            t(lang, "acc.balance"),
            money(balance),
            "good" if (balance or 0) > 0 else "warn",
        )
    )
    if spent is not None:
        info.lines.append(AccountLine(t(lang, "acc.spent"), money(spent)))
    if granted is not None:
        info.lines.append(AccountLine(t(lang, "acc.granted"), money(granted)))
    if status is not None:
        info.lines.append(
            AccountLine(
                t(lang, "acc.status"),
                str(status),
                "good" if str(status).lower() == "active" else "warn",
            )
        )
    # rusAPI does not publish a limit reset schedule; only the balance is shown
    # in the "All providers" tab. Tokens are never reported as a remainder.
    info.remaining = money(balance) if balance is not None else None
    return info
