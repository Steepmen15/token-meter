# -*- coding: utf-8 -*-
"""Collects data from every source and builds one DashboardData object.

The work is split in two parts:

* :func:`collect_accounts` — slow online checks (balances, limits, Zen daily
  usage). The result is a :class:`AccountSnapshot` that can be cached and
  refreshed on demand (key ``R`` in the interactive UI).
* :func:`build_dashboard` — cheap local aggregation for the selected period.
  It re-reads the OpenCode database each time, so switching periods shows
  fresh numbers without extra network calls.
"""

from __future__ import annotations

import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

from .config import (
    connected_provider_ids,
    has_gemini_key,
    load_provider_catalog,
    opencode_db_path,
    read_opencode_zen_credentials,
    read_openrouter_key,
    read_rusapi_credentials,
)
from .i18n import period_label, t
from .model import AccountInfo, AccountLine, DashboardData, ProviderTokens
from .money import DEFAULT_USD_RUB, get_usd_rub
from .settings import Settings
from .view import build_view
from .sources.gemini import gemini_account
from .sources.opencode_db import collect_opencode_usage
from .sources.opencode_zen import fetch_opencode_zen, zen_tokens_for_period
from .sources.openrouter import fetch_openrouter
from .sources.rusapi import fetch_rusapi

PERIODS: list[tuple[str, str]] = [
    ("today", "Сегодня"),
    ("7d", "7 дней"),
    ("30d", "30 дней"),
    ("all", "Всё время"),
]
PERIOD_LABELS = dict(PERIODS)
PERIOD_CHOICES = [key for key, _ in PERIODS]


@dataclass
class AccountSnapshot:
    """Result of the online checks plus OpenCode Zen daily usage."""

    accounts: list[AccountInfo] = field(default_factory=list)
    zen_days: list[dict[str, Any]] | None = None
    fetched_at: float = field(default_factory=time.monotonic)
    usd_rub: float = DEFAULT_USD_RUB


def period_start(period: str, now: datetime) -> datetime | None:
    """Start of the selected period in local time. None means all time."""
    today = now.replace(hour=0, minute=0, second=0, microsecond=0)
    if period == "today":
        return today
    if period == "7d":
        return today - timedelta(days=6)
    if period == "30d":
        return today - timedelta(days=29)
    return None


def _failed_account(provider_id: str, name: str, exc: Exception) -> AccountInfo:
    return AccountInfo(provider_id=provider_id, name=name, ok=False, error=str(exc)[:160])


def collect_accounts(
    db_path: Path | str | None = None,
    network: bool = True,
    timeout: float = 10.0,
    settings: Settings | None = None,
    usd_rub: float | None = None,
) -> AccountSnapshot:
    """Query balances and limits of every provider.

    Never raises because of a single provider: a failed request becomes an
    account entry with ``ok=False`` and a short error message. Values are
    already converted into ``settings.currency`` and labelled in
    ``settings.language``.
    """
    settings = (settings or Settings()).normalized()
    lang = settings.language
    db_file = Path(db_path) if db_path else opencode_db_path()
    if usd_rub is None:
        usd_rub = get_usd_rub(network=network, timeout=min(max(timeout, 0.5), 5.0))

    # Read credentials up front (main thread) so worker threads only do HTTP.
    openrouter_key = read_openrouter_key(db_file)
    zen_credentials = read_opencode_zen_credentials(db_file)
    rusapi_base, rusapi_key = read_rusapi_credentials(db_file)
    gemini_key = has_gemini_key(db_file)

    accounts: list[AccountInfo] = []
    zen_days: list[dict[str, Any]] | None = None

    # Only providers that are actually connected (a key or a sign-in was found)
    # get a card and a network request. Nothing is sent to providers the user
    # does not use, so the dashboard works the same for any set of keys.
    if network:
        with ThreadPoolExecutor(max_workers=3) as pool:
            fut_ru = (
                pool.submit(fetch_rusapi, rusapi_base, rusapi_key, timeout, settings, usd_rub)
                if rusapi_key
                else None
            )
            fut_or = (
                pool.submit(fetch_openrouter, openrouter_key, timeout, settings, usd_rub)
                if openrouter_key
                else None
            )
            fut_zen = (
                pool.submit(fetch_opencode_zen, zen_credentials, timeout, settings, usd_rub)
                if zen_credentials
                else None
            )

            if fut_ru is not None:
                try:
                    accounts.append(fut_ru.result())
                except Exception as exc:  # noqa: BLE001
                    accounts.append(_failed_account("rusapi", "rusAPI", exc))
            if fut_zen is not None:
                try:
                    zen_account, zen_days = fut_zen.result()
                except Exception as exc:  # noqa: BLE001
                    zen_account = _failed_account("opencode", "OpenCode Zen", exc)
                accounts.append(zen_account)
            if fut_or is not None:
                try:
                    accounts.append(fut_or.result())
                except Exception as exc:  # noqa: BLE001
                    accounts.append(_failed_account("openrouter", "OpenRouter", exc))
    else:
        accounts.append(
            AccountInfo(
                provider_id="_online",
                name=t(lang, "offline.account.name"),
                lines=[AccountLine(t(lang, "offline.status"), t(lang, "offline.disabled"), "dim")],
            )
        )
    if gemini_key:
        accounts.append(gemini_account(gemini_key, settings))
    return AccountSnapshot(accounts=accounts, zen_days=zen_days, usd_rub=float(usd_rub))


def build_dashboard(
    period: str = "7d",
    db_path: Path | str | None = None,
    network: bool = True,
    timeout: float = 10.0,
    now: datetime | None = None,
    snapshot: AccountSnapshot | None = None,
    settings: Settings | None = None,
    usd_rub: float | None = None,
) -> DashboardData:
    if period not in PERIOD_LABELS:
        raise ValueError(f"Unknown period: {period}")
    settings = (settings or Settings()).normalized()
    lang = settings.language
    now = now or datetime.now()
    start = period_start(period, now)
    start_ms = int(start.timestamp() * 1000) if start is not None else None
    start_date_iso = start.date().isoformat() if start is not None else None

    db_file = Path(db_path) if db_path else opencode_db_path()

    if snapshot is None:
        snapshot = collect_accounts(
            db_file, network=network, timeout=timeout, settings=settings, usd_rub=usd_rub
        )
    accounts = snapshot.accounts
    zen_days = snapshot.zen_days
    if usd_rub is None:
        usd_rub = snapshot.usd_rub

    db_providers, warnings = collect_opencode_usage(db_file, start_ms, lang=lang)
    db_map = {p.provider_id: p for p in db_providers}

    # --- merge token rows -------------------------------------------------
    tokens: list[ProviderTokens] = []

    if "rusapi" in db_map:
        tokens.append(db_map["rusapi"])

    # OpenCode Zen: Console API is the source of truth when it answered.
    if zen_days is not None:
        tokens.append(zen_tokens_for_period(zen_days, start_date_iso))
    elif "opencode" in db_map:
        tokens.append(db_map["opencode"])

    if "openrouter" in db_map:
        or_row = db_map["openrouter"]
        or_row.note = t(lang, "note.openrouter")
        tokens.append(or_row)

    for gid in ("google", "gemini"):
        if gid in db_map:
            tokens.append(db_map[gid])

    handled = {"rusapi", "opencode", "openrouter", "google", "gemini"}
    for provider in db_providers:
        if provider.provider_id not in handled:
            tokens.append(provider)

    # "All providers" tab: a provider counts as connected when it has a key,
    # a sign-in, a config entry or a live account card; providers that only
    # appear in the usage history must not be listed as connected.
    connected = connected_provider_ids(db_file)
    connected.update(a.provider_id for a in accounts if a.provider_id and not a.provider_id.startswith("_"))

    return DashboardData(
        period=period,
        generated_at=now,
        tokens=tokens,
        accounts=accounts,
        warnings=warnings,
        db_path=str(db_file),
        settings=settings,
        usd_rub=float(usd_rub or DEFAULT_USD_RUB),
        connected=sorted(connected),
        catalog=load_provider_catalog(db_file),
    )


def _totals_dict(totals) -> dict[str, Any]:
    return {
        "requests": totals.requests,
        "input": totals.input,
        "output": totals.output,
        "reasoning": totals.reasoning,
        "cache_read": totals.cache_read,
        "cache_write": totals.cache_write,
        "total": totals.total,
        "cost_usd": round(totals.cost, 6),
    }


def dashboard_to_dict(data: DashboardData) -> dict[str, Any]:
    lang = data.settings.language
    return {
        "generated_at": data.generated_at.isoformat(timespec="seconds"),
        "period": data.period,
        "period_label": period_label(data.period, lang),
        "language": lang,
        "currency": data.settings.currency,
        "display": data.settings.display,
        "usd_rub": data.usd_rub,
        "opencode_db": data.db_path,
        "tokens": [
            {
                "provider_id": p.provider_id,
                "name": p.name,
                "source": p.source,
                "breakdown": p.breakdown,
                "note": p.note,
                **_totals_dict(p.totals),
                "models": [
                    {"model": m.model, **_totals_dict(m.totals)} for m in p.models
                ],
            }
            for p in data.tokens
        ],
        "accounts": [
            {
                "provider_id": a.provider_id,
                "name": a.name,
                "ok": a.ok,
                "error": a.error,
                "url": a.url,
                "lines": [
                    {"label": line.label, "value": line.value, "tone": line.tone}
                    for line in a.lines
                ],
            }
            for a in data.accounts
        ],
        "warnings": data.warnings,
        # Formatted blocks for the native GUI plugin (Rune): localized labels,
        # ready-to-show numbers, same values as the terminal frame.
        "view": build_view(data),
    }
