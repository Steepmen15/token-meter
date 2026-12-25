# -*- coding: utf-8 -*-
"""OpenRouter key budget and spend (GET /api/v1/key, /api/v1/credits).

Note: detailed token activity (GET /api/v1/activity) is available only to
management keys. With a regular key we show spend/limit here and take token
counts for OpenRouter calls from OpenCode's local database.
"""

from __future__ import annotations

from ..formatting import fmt_money
from ..i18n import t
from ..model import AccountInfo, AccountLine
from ..money import DEFAULT_USD_RUB, convert_money
from ..settings import Settings
from .http import HttpError, get_json

KEY_URL = "https://openrouter.ai/api/v1/key"
CREDITS_URL = "https://openrouter.ai/api/v1/credits"


def fetch_openrouter(
    api_key: str | None,
    timeout: float = 10.0,
    settings: Settings | None = None,
    usd_rub: float | None = None,
) -> AccountInfo:
    settings = (settings or Settings()).normalized()
    lang, target = settings.language, settings.currency
    rate = usd_rub or DEFAULT_USD_RUB
    info = AccountInfo(provider_id="openrouter", name="OpenRouter", url="https://openrouter.ai/activity")
    if not api_key:
        info.ok = False
        info.error = t(lang, "or.err_nokey")
        return info

    headers = {"Authorization": "Bearer " + api_key}
    try:
        payload = get_json(KEY_URL, headers=headers, timeout=timeout, lang=lang)
    except HttpError as exc:
        info.ok = False
        info.error = str(exc)
        return info

    data = payload.get("data") if isinstance(payload, dict) else None
    if not isinstance(data, dict):
        info.ok = False
        info.error = t(lang, "or.err_bad")
        return info

    def money(value: object) -> float:
        try:
            return float(value or 0.0)
        except (TypeError, ValueError):
            return 0.0

    def fmt(value: float) -> str:
        return fmt_money(convert_money(value, "USD", target, rate), target)

    usage = money(data.get("usage"))
    daily = money(data.get("usage_daily"))
    weekly = money(data.get("usage_weekly"))
    monthly = money(data.get("usage_monthly"))

    info.lines.append(AccountLine(t(lang, "or.key_spend"), fmt(usage)))
    info.lines.append(
        AccountLine(
            t(lang, "or.periods"),
            f"{fmt(daily)} / {fmt(weekly)} / {fmt(monthly)}",
        )
    )

    limit = data.get("limit")
    remaining = data.get("limit_remaining")
    if limit is None:
        info.lines.append(AccountLine(t(lang, "or.key_limit"), t(lang, "acc.not_set")))
    else:
        info.lines.append(
            AccountLine(
                t(lang, "or.key_limit"),
                f"{fmt(money(limit))} · {t(lang, 'acc.left')} {fmt(money(remaining))}",
                "good" if money(remaining) > 0 else "warn",
            )
        )

    # Account credits may be unavailable for some key types; never fail the card because of it.
    try:
        credits_payload = get_json(CREDITS_URL, headers=headers, timeout=timeout, lang=lang)
        credits = credits_payload.get("data") if isinstance(credits_payload, dict) else None
        if isinstance(credits, dict):
            total_credits = money(credits.get("total_credits"))
            total_usage = money(credits.get("total_usage"))
            left = max(0.0, total_credits - total_usage)
            info.lines.append(
                AccountLine(
                    t(lang, "or.credits"),
                    f"{fmt(total_credits)} · {t(lang, 'acc.left')} {fmt(left)}",
                    "good" if left > 0 else "dim",
                )
            )
    except HttpError:
        pass

    info.lines.append(
        AccountLine(t(lang, "or.plan"), t(lang, "or.free") if data.get("is_free_tier") else t(lang, "or.paid"))
    )
    return info
