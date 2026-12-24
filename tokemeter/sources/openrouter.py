# -*- coding: utf-8 -*-
"""OpenRouter key budget and spend (GET /api/v1/key, /api/v1/credits).

Note: detailed token activity (GET /api/v1/activity) is available only to
management keys. With a regular key we show spend/limit here and take token
counts for OpenRouter calls from OpenCode's local database.
"""

from __future__ import annotations

from ..formatting import fmt_money
from ..model import AccountInfo, AccountLine
from .http import HttpError, get_json

KEY_URL = "https://openrouter.ai/api/v1/key"
CREDITS_URL = "https://openrouter.ai/api/v1/credits"


def fetch_openrouter(api_key: str | None, timeout: float = 10.0) -> AccountInfo:
    info = AccountInfo(provider_id="openrouter", name="OpenRouter", url="https://openrouter.ai/activity")
    if not api_key:
        info.ok = False
        info.error = "ключ не найден (OPENROUTER_API_KEY или вход в OpenCode)"
        return info

    headers = {"Authorization": "Bearer " + api_key}
    try:
        payload = get_json(KEY_URL, headers=headers, timeout=timeout)
    except HttpError as exc:
        info.ok = False
        info.error = str(exc)
        return info

    data = payload.get("data") if isinstance(payload, dict) else None
    if not isinstance(data, dict):
        info.ok = False
        info.error = "неожиданный ответ OpenRouter"
        return info

    def money(value: object) -> float:
        try:
            return float(value or 0.0)
        except (TypeError, ValueError):
            return 0.0

    usage = money(data.get("usage"))
    daily = money(data.get("usage_daily"))
    weekly = money(data.get("usage_weekly"))
    monthly = money(data.get("usage_monthly"))

    info.lines.append(AccountLine("Расход по ключу", fmt_money(usage)))
    info.lines.append(
        AccountLine(
            "День / 7 дн. / 30 дн.",
            f"{fmt_money(daily)} / {fmt_money(weekly)} / {fmt_money(monthly)}",
        )
    )

    limit = data.get("limit")
    remaining = data.get("limit_remaining")
    if limit is None:
        info.lines.append(AccountLine("Лимит ключа", "не задан"))
    else:
        info.lines.append(
            AccountLine(
                "Лимит ключа",
                f"{fmt_money(money(limit))} · осталось {fmt_money(money(remaining))}",
                "good" if money(remaining) > 0 else "warn",
            )
        )

    # Account credits may be unavailable for some key types; never fail the card because of it.
    try:
        credits_payload = get_json(CREDITS_URL, headers=headers, timeout=timeout)
        credits = credits_payload.get("data") if isinstance(credits_payload, dict) else None
        if isinstance(credits, dict):
            total_credits = money(credits.get("total_credits"))
            total_usage = money(credits.get("total_usage"))
            left = max(0.0, total_credits - total_usage)
            info.lines.append(
                AccountLine(
                    "Кредиты аккаунта",
                    f"{fmt_money(total_credits)} · осталось {fmt_money(left)}",
                    "good" if left > 0 else "dim",
                )
            )
    except HttpError:
        pass

    info.lines.append(AccountLine("Тариф", "Free" if data.get("is_free_tier") else "платный"))
    return info
