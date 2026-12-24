# -*- coding: utf-8 -*-
"""OpenCode Zen account: balance and daily token usage via OpenCode Console API.

Uses the OpenCode Console sign-in that OpenCode stores in its credential table
(integration ``opencode``): Bearer access token plus optional ``x-org-id``.
"""

from __future__ import annotations

import time
from typing import Any

from ..formatting import fmt_compact, fmt_money
from ..model import AccountInfo, AccountLine
from .http import HttpError, get_json

MICRO_CENTS_PER_DOLLAR = 100_000_000
# Cloudflare in front of the Console blocks the default Python-urllib signature.
CONSOLE_USER_AGENT = "opencode/2.6.7 TokenMeter"


def _number(value: Any) -> float | None:
    if value is None:
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _usd(micro_cents: float | None) -> float | None:
    if micro_cents is None:
        return None
    return micro_cents / MICRO_CENTS_PER_DOLLAR


def mask_email(email: Any) -> str:
    """Hide most of an e-mail address: ``glebb15000@gmail.com`` -> ``gl***@gmail.com``.

    The dashboard ends up in screenshots and streams, so the account line
    never shows the full address.
    """
    text = str(email or "").strip()
    if "@" not in text:
        return text
    local, _, domain = text.partition("@")
    if not local:
        masked = "***"
    elif len(local) <= 2:
        masked = local[:1] + "***"
    else:
        masked = local[:2] + "***"
    return f"{masked}@{domain}"


def _parse_days(payload: Any) -> list[dict[str, Any]]:
    days: list[dict[str, Any]] = []
    if not isinstance(payload, list):
        return days
    for item in payload:
        if not isinstance(item, dict) or not isinstance(item.get("date"), str):
            continue
        tokens = _number(item.get("totalTokens"))
        requests = _number(item.get("totalRequests"))
        cost_micro_raw = _number(item.get("totalCostMicroCents"))
        if tokens is None and requests is None and cost_micro_raw is None:
            continue
        cost_micro = cost_micro_raw or 0.0
        days.append(
            {
                "date": item["date"],
                "tokens": int(_number(item.get("totalTokens")) or 0),
                "requests": int(_number(item.get("totalRequests")) or 0),
                "cost_usd": cost_micro / MICRO_CENTS_PER_DOLLAR,
            }
        )
    days.sort(key=lambda d: d["date"])
    return days


def fetch_opencode_zen(
    credentials: dict[str, Any] | None,
    timeout: float = 10.0,
) -> tuple[AccountInfo, list[dict[str, Any]] | None]:
    """Return (account info, daily usage rows) for OpenCode Zen."""
    info = AccountInfo(
        provider_id="opencode",
        name="OpenCode Zen",
        url="https://opencode.ai/console",
    )
    if not credentials or not credentials.get("token"):
        info.ok = False
        info.error = "вход в OpenCode Zen не найден (нужен вход через OpenCode)"
        return info, None

    expires = credentials.get("expires")
    if isinstance(expires, (int, float)) and expires and expires < time.time() * 1000:
        info.ok = False
        info.error = "сессия OpenCode Console истекла — откройте OpenCode, чтобы обновить вход"
        return info, None

    server = str(credentials.get("server") or "https://opencode.ai/console").rstrip("/")
    headers = {"Authorization": "Bearer " + credentials["token"]}
    if credentials.get("org_id"):
        headers["x-org-id"] = str(credentials["org_id"])

    def route(path: str) -> Any:
        return get_json(
            f"{server}/api/{path}",
            headers=headers,
            timeout=timeout,
            user_agent=CONSOLE_USER_AGENT,
        )

    try:
        status = route("billing/status")
    except HttpError as exc:
        info.ok = False
        info.error = str(exc)
        return info, None
    if not isinstance(status, dict):
        info.ok = False
        info.error = "неожиданный ответ OpenCode Console"
        return info, None

    balance_micro = _number(status.get("balanceMicroCents"))
    available_micro = _number(status.get("availableMicroCents"))
    limit_micro = _number(status.get("creditLimitMicroCents"))
    balance_usd = _usd(balance_micro)
    available_usd = _usd(available_micro)
    limit_usd = _usd(limit_micro)

    # Optional routes: failures must not break the card.
    days: list[dict[str, Any]] | None = None
    days_error: str | None = None
    try:
        days = _parse_days(route("usage/cost-by-day"))
    except HttpError as exc:
        days_error = str(exc)
    try:
        account = route("billing/account")
        if isinstance(account, dict) and limit_usd is None:
            limit_usd = _usd(_number(account.get("creditLimitMicroCents")))
    except HttpError:
        pass

    balance_text = fmt_money(balance_usd)
    if available_usd is not None and available_micro != balance_micro and available_usd != balance_usd:
        balance_text += f" · доступно {fmt_money(available_usd)}"
    info.lines.append(
        AccountLine(
            "Баланс",
            balance_text,
            "good" if (balance_usd or 0) > 0 else "warn",
        )
    )
    if limit_usd is None:
        info.lines.append(AccountLine("Лимит", "не задан"))
    else:
        info.lines.append(AccountLine("Лимит", fmt_money(limit_usd)))

    billing_mode = status.get("billingMode")
    mode = status.get("mode")
    mode_parts = [str(p) for p in (billing_mode, mode) if p]
    if mode_parts:
        info.lines.append(AccountLine("Режим", " · ".join(mode_parts)))

    if days is not None:
        today = time.strftime("%Y-%m")
        month_cost = sum(d["cost_usd"] for d in days if d["date"].startswith(today))
        month_tokens = sum(d["tokens"] for d in days if d["date"].startswith(today))
        info.lines.append(
            AccountLine(
                "За этот месяц",
                f"{fmt_money(month_cost)} · {fmt_compact(month_tokens)} токенов",
            )
        )
    elif days_error:
        info.lines.append(AccountLine("Статистика токенов", "недоступна: " + days_error, "warn"))

    if credentials.get("email"):
        info.lines.append(AccountLine("Аккаунт", mask_email(credentials["email"]), "dim"))
    return info, days


def zen_tokens_for_period(days: list[dict[str, Any]], start_date_iso: str | None) -> "ProviderTokens":
    """Aggregate daily Zen rows into token totals for the selected period.

    The Console API only returns a single token number per day (no breakdown
    by model or token type), so the row is marked with ``breakdown=False``.
    """
    from ..model import ProviderTokens, TokenTotals

    selected = [d for d in days if start_date_iso is None or d["date"] >= start_date_iso]
    totals = TokenTotals(
        requests=sum(d["requests"] for d in selected),
        total_override=sum(d["tokens"] for d in selected),
        cost=sum(d["cost_usd"] for d in selected),
    )
    return ProviderTokens(
        provider_id="opencode",
        name="OpenCode Zen",
        source="Zen API",
        totals=totals,
        models=[],
        breakdown=False,
    )
