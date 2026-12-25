# -*- coding: utf-8 -*-
"""OpenCode Zen account: balance and daily token usage via OpenCode Console API.

Uses the OpenCode Console sign-in that OpenCode stores in its credential table
(integration ``opencode``): Bearer access token plus optional ``x-org-id``.
"""

from __future__ import annotations

import time
from datetime import datetime, timezone
from typing import Any

from ..formatting import fmt_compact, fmt_money
from ..i18n import t
from ..model import AccountInfo, AccountLine
from ..money import DEFAULT_USD_RUB, convert_money
from ..settings import Settings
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
    """Hide most of an e-mail address: ``someone@example.com`` -> ``so***@example.com``.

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


def _parse_iso(value: Any) -> datetime | None:
    """Parse an ISO-8601 timestamp (``...Z`` or with an offset) as UTC."""
    text = str(value or "").strip()
    if not text:
        return None
    try:
        if text.endswith("Z"):
            text = text[:-1] + "+00:00"
        parsed = datetime.fromisoformat(text)
    except ValueError:
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc)


def _month_start_utc(moment: datetime) -> datetime:
    """00:00 UTC on the 1st of the month after ``moment``."""
    year, month = moment.year, moment.month + 1
    if month > 12:
        year, month = year + 1, 1
    return datetime(year, month, 1, tzinfo=timezone.utc)


def _parse_budgets(payload: Any) -> list[dict[str, Any]]:
    """Parse ``policies/current-budgets`` rows that have a dollar limit."""
    budgets: list[dict[str, Any]] = []
    if not isinstance(payload, list):
        return budgets
    for item in payload:
        if not isinstance(item, dict):
            continue
        limit = _number(item.get("limitDollars"))
        if limit is None:
            continue
        spent = _number(item.get("spentDollars")) or 0.0
        budgets.append(
            {
                "limit_usd": limit,
                "spent_usd": spent,
                "remaining_usd": max(0.0, limit - spent),
                "resets_at": _parse_iso(item.get("resetsAt")),
                "coverage": item.get("coverage"),
                "per": item.get("per"),
            }
        )
    return budgets


def _pick_budget(budgets: list[dict[str, Any]]) -> dict[str, Any] | None:
    """The budget closest to being exhausted (smallest remainder), if any."""
    if not budgets:
        return None
    return min(budgets, key=lambda b: (b["remaining_usd"], b["limit_usd"]))


def format_reset_in(delta_seconds: float, lang: str) -> str:
    """Human "how long until reset" text: ``2 д 3 ч`` / ``2d 3h``."""
    if delta_seconds < 60:
        return t(lang, "reset.soon")
    total_minutes = int(delta_seconds // 60)
    days, rest = divmod(total_minutes, 1440)
    hours, minutes = divmod(rest, 60)
    if days > 0:
        return t(lang, "reset.days", d=days, h=hours)
    if hours > 0:
        return t(lang, "reset.hours", h=hours, m=minutes)
    return t(lang, "reset.minutes", m=minutes)


def summarize_budgets(
    payload: Any,
    lang: str,
    now: datetime | None = None,
) -> dict[str, Any] | None:
    """Pick the tightest budget and describe it for the account card and the tab.

    Returns ``None`` when the account has no budgets. ``reset_at`` is taken
    from ``resetsAt``; when the provider omits it, budgets are treated as
    monthly and reset at 00:00 UTC on the 1st of the next month.
    """
    budgets = _parse_budgets(payload)
    budget = _pick_budget(budgets)
    if budget is None:
        return None
    moment = (now or datetime.now(timezone.utc)).astimezone(timezone.utc)
    reset_at = budget["resets_at"] or _month_start_utc(moment)
    delta = (reset_at - moment).total_seconds()
    return {
        "limit_usd": budget["limit_usd"],
        "spent_usd": budget["spent_usd"],
        "remaining_usd": budget["remaining_usd"],
        "reset_at": reset_at,
        "reset_text": format_reset_in(delta, lang),
        "date_text": reset_at.strftime("%d.%m %H:%M"),
    }


def fetch_opencode_zen(
    credentials: dict[str, Any] | None,
    timeout: float = 10.0,
    settings: Settings | None = None,
    usd_rub: float | None = None,
) -> tuple[AccountInfo, list[dict[str, Any]] | None]:
    """Return (account info, daily usage rows) for OpenCode Zen."""
    settings = (settings or Settings()).normalized()
    lang, target = settings.language, settings.currency
    rate = usd_rub or DEFAULT_USD_RUB

    def fmt(value_usd: float | None) -> str:
        return fmt_money(convert_money(value_usd, "USD", target, rate), target)

    info = AccountInfo(
        provider_id="opencode",
        name="OpenCode Zen",
        url="https://opencode.ai/console",
    )
    if not credentials or not credentials.get("token"):
        info.ok = False
        info.error = t(lang, "zen.err_nokey")
        return info, None

    expires = credentials.get("expires")
    if isinstance(expires, (int, float)) and expires and expires < time.time() * 1000:
        info.ok = False
        info.error = t(lang, "zen.err_expired")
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
            lang=lang,
        )

    try:
        status = route("billing/status")
    except HttpError as exc:
        info.ok = False
        info.error = str(exc)
        return info, None
    if not isinstance(status, dict):
        info.ok = False
        info.error = t(lang, "zen.err_bad")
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
    # Spending budgets (Console → Limits). Optional: not every account has one.
    budget: dict[str, Any] | None = None
    try:
        budget = summarize_budgets(route("policies/current-budgets"), lang)
    except HttpError:
        budget = None

    balance_text = fmt(balance_usd)
    if available_usd is not None and available_micro != balance_micro and available_usd != balance_usd:
        balance_text += f" · {t(lang, 'acc.available')} {fmt(available_usd)}"
    info.lines.append(
        AccountLine(
            t(lang, "acc.balance"),
            balance_text,
            "good" if (balance_usd or 0) > 0 else "warn",
        )
    )
    if limit_usd is None:
        info.lines.append(AccountLine(t(lang, "acc.limit"), t(lang, "acc.not_set")))
    else:
        info.lines.append(AccountLine(t(lang, "acc.limit"), fmt(limit_usd)))

    billing_mode = status.get("billingMode")
    mode = status.get("mode")
    mode_parts = [str(p) for p in (billing_mode, mode) if p]
    if mode_parts:
        info.lines.append(AccountLine(t(lang, "acc.mode"), " · ".join(mode_parts)))

    if days is not None:
        today = time.strftime("%Y-%m")
        month_cost = sum(d["cost_usd"] for d in days if d["date"].startswith(today))
        month_tokens = sum(d["tokens"] for d in days if d["date"].startswith(today))
        info.lines.append(
            AccountLine(
                t(lang, "zen.this_month"),
                f"{fmt(month_cost)} · {fmt_compact(month_tokens, lang)} {t(lang, 'tokens.word')}",
            )
        )
    elif days_error:
        info.lines.append(
            AccountLine(t(lang, "zen.stats"), t(lang, "zen.unavailable", error=days_error), "warn")
        )

    if budget is not None:
        info.lines.append(
            AccountLine(
                t(lang, "acc.budget"),
                f"{fmt(budget['spent_usd'])} / {fmt(budget['limit_usd'])}"
                f" · {t(lang, 'acc.left')} {fmt(budget['remaining_usd'])}",
                "good" if budget["remaining_usd"] > 0 else "warn",
            )
        )
        info.lines.append(
            AccountLine(
                t(lang, "acc.reset"),
                t(lang, "reset.line", when=budget["reset_text"], date=budget["date_text"]),
            )
        )
        info.reset = budget["reset_text"]

    if credentials.get("email"):
        info.lines.append(AccountLine(t(lang, "acc.account"), mask_email(credentials["email"]), "dim"))

    # How much money is actually available: prepaid balance plus any credit
    # limit ("available"), falling back to the plain balance.
    left_usd = available_usd if available_usd is not None else balance_usd
    info.remaining = fmt(left_usd) if left_usd is not None else None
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
