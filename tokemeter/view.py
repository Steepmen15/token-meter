# -*- coding: utf-8 -*-
"""Presentation model for the Rune (GUI) plugin.

``build_view`` turns a :class:`DashboardData` into a JSON-serializable tree of
blocks that the GUI plugin draws with native OpenCode components (cards, rows,
pills, metric figures) instead of a monospace text frame. All translation,
number formatting and currency conversion stay here, in Python, so the window
shows exactly the same numbers as the terminal dashboard while inheriting the
app's current theme colours, fonts and light/dark scheme automatically.
"""

from __future__ import annotations

from typing import Any

from .config import PROVIDER_NAMES, provider_display_name
from .formatting import fmt_compact, fmt_int, fmt_money
from .i18n import period_label, plural, t
from .model import DashboardData, ProviderTokens, TokenTotals
from .money import DEFAULT_USD_RUB, convert_money
from .settings import Settings

BREAKDOWN_KEYS = ("input", "output", "reasoning", "cache_read", "cache_write")
PROVIDER_KEYS = ("total", "requests", "input", "output", "cache_read", "cache_write", "cost")
TOKEN_PROVIDER_KEYS = ("total", "requests", "input", "output", "cache_read", "cache_write")


def _money(value_usd: float, s: Settings, rate: float) -> str:
    """Format a USD amount in the user's currency."""
    return fmt_money(convert_money(value_usd, "USD", s.currency, rate), s.currency)


def _rate_text(rate: float, lang: str) -> str:
    return t(lang, "rate.note", rate=f"{rate:.2f}".replace(".", ","))


def _provider_columns(s: Settings, lang: str) -> list[dict[str, str]]:
    if s.display == "money":
        keys: tuple[str, ...] = ("cost",)
    elif s.display == "tokens":
        keys = TOKEN_PROVIDER_KEYS
    else:
        keys = PROVIDER_KEYS
    return [
        {"key": key, "title": t(lang, "col." + ("tokens" if key == "total" else key))}
        for key in keys
    ]


def _provider_row(provider: ProviderTokens, s: Settings, lang: str, rate: float) -> dict[str, Any]:
    totals = provider.totals
    row: dict[str, Any] = {
        "id": provider.provider_id,
        "name": provider.name,
        "total": fmt_compact(totals.total, lang),
        "requests": fmt_int(totals.requests),
        "cost": None,
    }
    for key in ("input", "output", "cache_read", "cache_write"):
        row[key] = fmt_compact(getattr(totals, key), lang) if provider.breakdown else None
    if s.display != "tokens" and (totals.cost > 0 or s.display == "money"):
        row["cost"] = _money(totals.cost, s, rate)
    return row


def _summary(data: DashboardData, s: Settings, lang: str, rate: float) -> dict[str, Any] | None:
    if not data.tokens:
        return None
    total = TokenTotals()
    for provider in data.tokens:
        total.add(provider.totals)

    show_tokens = s.display in ("both", "tokens")
    show_money = s.display in ("both", "money")
    summary: dict[str, Any] = {
        "tokens": None,
        "tokens_word": None,
        "requests": None,
        "requests_word": None,
        "cost": None,
        "breakdown": [],
        "without": None,
    }
    if show_tokens:
        summary["tokens"] = fmt_compact(total.total, lang)
        summary["tokens_word"] = t(lang, "tokens.word")
        summary["requests"] = fmt_int(total.requests)
        summary["requests_word"] = plural(lang, total.requests, "requests")
        if total.input or total.output or total.reasoning or total.cache_read or total.cache_write:
            summary["breakdown"] = [
                {"key": key, "label": t(lang, "type." + key), "value": fmt_compact(getattr(total, key), lang)}
                for key in BREAKDOWN_KEYS
            ]
        without = [p.name for p in data.tokens if not p.breakdown and p.totals.total > 0]
        if without:
            summary["without"] = t(lang, "without.names", names=", ".join(without))
    if show_money and (s.display == "money" or total.cost > 0):
        summary["cost"] = _money(total.cost, s, rate)
    return summary


def _notes(data: DashboardData, s: Settings, lang: str) -> list[str]:
    show_tokens = s.display in ("both", "tokens")
    notes: list[str] = []
    for provider in data.tokens:
        if show_tokens and not provider.breakdown and provider.totals.total > 0:
            notes.append(t(lang, "note.no_breakdown", name=provider.name))
        if provider.note:
            notes.append(f"{provider.name}: {provider.note}")
    return notes


def _models(data: DashboardData, s: Settings, lang: str, rate: float) -> dict[str, Any]:
    show_tokens = s.display in ("both", "tokens")
    show_money = s.display in ("both", "money")
    groups: list[dict[str, Any]] = []
    for provider in data.tokens:
        if not provider.models:
            continue
        rows: list[dict[str, Any]] = []
        for index, usage in enumerate(provider.models):
            totals = usage.totals
            cost: str | None = None
            if show_money and (totals.cost > 0 or s.display == "money"):
                cost = _money(totals.cost, s, rate)
            rows.append(
                {
                    "id": f"{provider.provider_id}-{index}",
                    "model": usage.model,
                    "total": fmt_compact(totals.total, lang) if show_tokens else None,
                    "requests": fmt_int(totals.requests) if show_tokens else None,
                    "cost": cost,
                }
            )
        groups.append(
            {
                "id": provider.provider_id,
                "name": provider.name,
                "source": provider.source,
                "rows": rows,
            }
        )

    columns: list[dict[str, str]] = []
    if show_tokens:
        columns.append({"key": "total", "title": t(lang, "col.tokens")})
        columns.append({"key": "requests", "title": t(lang, "col.requests")})
    has_cost = any(row["cost"] is not None for group in groups for row in group["rows"])
    if show_money and (s.display == "money" or has_cost):
        columns.append({"key": "cost", "title": t(lang, "col.cost")})
    return {
        "heading": t(lang, "section.models"),
        "name_title": t(lang, "col.model"),
        "columns": columns,
        "groups": groups,
    }


def _accounts(data: DashboardData, lang: str) -> list[dict[str, Any]]:
    items: list[dict[str, Any]] = []
    for account in data.accounts:
        if not account.ok:
            error = account.error or t(lang, "unknown.error")
            lines = [{"label": t(lang, "error"), "value": error, "tone": "warn"}]
        else:
            error = None
            lines = [{"label": line.label, "value": line.value, "tone": line.tone} for line in account.lines]
            if not lines:
                lines = [{"label": t(lang, "status"), "value": t(lang, "no.data"), "tone": "dim"}]
        items.append(
            {
                "id": account.provider_id,
                "name": account.name,
                "ok": account.ok,
                "error": error,
                "lines": lines,
            }
        )
    return items


def _all_providers(data: DashboardData, lang: str) -> dict[str, Any]:
    """The "All providers" tab: every provider OpenCode knows about.

    Connected providers (key / sign-in / config entry / account card) come
    first, then providers that only appear in the usage history, then the rest
    of OpenCode's catalog alphabetically. "Remaining" and "resets in" come from
    the account checks: providers report balances or limits in money, never a
    number of tokens left, so that is what is shown when it is available.
    """
    dash = "—"
    no_data = t(lang, "no.data")
    catalog_names: dict[str, str] = {}
    for pair in data.catalog or []:
        if len(pair) == 2 and pair[0] and pair[1]:
            catalog_names.setdefault(str(pair[0]), str(pair[1]))
    if not catalog_names:
        # The dashboard normally fills ``catalog`` from OpenCode's database;
        # for hand-built data fall back to the built-in provider list.
        seen_names: set[str] = set()
        for pid, name in PROVIDER_NAMES.items():
            if name.lower() in seen_names:
                continue
            seen_names.add(name.lower())
            catalog_names[pid] = name

    accounts = {
        a.provider_id: a for a in data.accounts if a.provider_id and not a.provider_id.startswith("_")
    }
    connected = set(data.connected or []) | set(accounts)
    usage_ids = {p.provider_id for p in data.tokens}
    ids = connected | usage_ids | set(catalog_names)

    ranked: list[tuple[int, str, str, dict[str, Any]]] = []
    for pid in ids:
        if pid in connected:
            rank, state = 0, "connected"
        elif pid in usage_ids:
            rank, state = 1, "history"
        else:
            rank, state = 2, "catalog"
        name = PROVIDER_NAMES.get(pid) or catalog_names.get(pid) or provider_display_name(pid)
        account = accounts.get(pid)
        if account is not None and account.ok:
            remaining = account.remaining
            reset = account.reset
            if remaining is None and state == "connected":
                remaining = no_data
        elif state == "connected":
            remaining = no_data
            reset = None
        else:
            remaining = dash
            reset = dash
        row = {
            "id": pid,
            "name": name,
            "status": t(lang, "state." + state),
            "status_key": state,
            "remaining": remaining if remaining is not None else dash,
            "remaining_tone": "normal" if remaining not in (None, no_data, dash) else "dim",
            "reset": reset if reset else dash,
            "reset_tone": "normal" if reset else "dim",
        }
        ranked.append((rank, name.lower(), pid, row))
    ranked.sort(key=lambda item: (item[0], item[1], item[2]))
    rows = [item[3] for item in ranked]
    connected_count = sum(1 for row in rows if row["status_key"] == "connected")
    return {
        "heading": t(lang, "section.all_providers"),
        "count": t(lang, "all_providers.count", connected=connected_count, total=len(rows)),
        "name_title": t(lang, "col.provider"),
        "columns": [
            {"key": "name", "title": t(lang, "col.provider")},
            {"key": "status", "title": t(lang, "col.state")},
            {"key": "remaining", "title": t(lang, "col.remaining")},
            {"key": "reset", "title": t(lang, "col.reset")},
        ],
        "rows": rows,
        "note": t(lang, "all_providers.note"),
        "none": t(lang, "all_providers.none").strip(),
    }


def build_view(data: DashboardData, settings: Settings | None = None, usd_rub: float | None = None) -> dict[str, Any]:
    """Localized, formatted blocks for the native GUI (JSON-serializable)."""
    s = (settings or data.settings or Settings()).normalized()
    lang = s.language
    rate = float(usd_rub if usd_rub else (data.usd_rub or DEFAULT_USD_RUB))
    period_upper = period_label(data.period, lang).upper()
    heading_key = "section.cost" if s.display == "money" else "section.tokens"
    return {
        "language": lang,
        "currency": s.currency,
        "display": s.display,
        "tagline": t(lang, "tagline"),
        "updated": t(lang, "updated", time=data.generated_at.strftime("%d.%m %H:%M:%S")),
        "heading": t(lang, heading_key, period=period_upper),
        "empty_text": t(lang, "empty.tokens").strip(),
        "totals": _summary(data, s, lang, rate),
        "providers": {
            "heading": t(lang, "section.providers"),
            "name_title": t(lang, "col.provider"),
            "columns": _provider_columns(s, lang),
            "rows": [_provider_row(p, s, lang, rate) for p in data.tokens],
        },
        "notes": _notes(data, s, lang),
        "models": _models(data, s, lang, rate),
        "accounts": {
            "heading": t(lang, "section.accounts"),
            "rate": _rate_text(rate, lang),
            "none": t(lang, "accounts.none").strip(),
            "items": _accounts(data, lang),
        },
        "all_providers": _all_providers(data, lang),
        "warnings": list(data.warnings),
    }
