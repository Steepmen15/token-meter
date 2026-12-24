# -*- coding: utf-8 -*-
"""rusAPI balance (GET {baseURL}/balance, OpenAI-compatible reseller)."""

from __future__ import annotations

from ..formatting import fmt_money
from ..model import AccountInfo, AccountLine
from .http import HttpError, get_json


def fetch_rusapi(base_url: str | None, api_key: str | None, timeout: float = 10.0) -> AccountInfo:
    info = AccountInfo(provider_id="rusapi", name="rusAPI", url="https://rusapix.ru")
    if not api_key or not base_url:
        info.ok = False
        info.error = "ключ или адрес API не найден (RUSAPI_API_KEY / provider.rusapi)"
        return info

    url = base_url.rstrip("/") + "/balance"
    try:
        payload = get_json(url, headers={"Authorization": "Bearer " + api_key}, timeout=timeout)
    except HttpError as exc:
        info.ok = False
        info.error = str(exc)
        return info
    if not isinstance(payload, dict):
        info.ok = False
        info.error = "неожиданный ответ rusAPI"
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

    balance = number("balance_rub")
    spent = number("spent_rub")
    granted = number("granted_rub")
    status = payload.get("status")

    info.lines.append(
        AccountLine(
            "Баланс",
            fmt_money(balance, currency),
            "good" if (balance or 0) > 0 else "warn",
        )
    )
    if spent is not None:
        info.lines.append(AccountLine("Потрачено", fmt_money(spent, currency)))
    if granted is not None:
        info.lines.append(AccountLine("Начислено", fmt_money(granted, currency)))
    if status is not None:
        info.lines.append(
            AccountLine(
                "Статус",
                str(status),
                "good" if str(status).lower() == "active" else "warn",
            )
        )
    return info
