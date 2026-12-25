# -*- coding: utf-8 -*-
"""Pure rendering: DashboardData -> list of styled text lines.

There is no I/O in this module, so the layout can be tested in isolation
(see ``tests/test_render.py``) and reused by other front-ends.

Display preferences come from ``data.settings`` (language, currency and what
to show: tokens, money or both). Money values are converted into the chosen
currency using ``data.usd_rub`` unless explicit overrides are passed.
"""

from __future__ import annotations

import re
import textwrap
from typing import Iterable

from ..formatting import fit, fmt_compact, fmt_int, fmt_money, truncate
from ..i18n import period_label, periods, plural, t
from ..model import AccountInfo, DashboardData, ProviderTokens, TokenTotals
from ..money import DEFAULT_USD_RUB, convert_money
from ..settings import Settings
from .theme import Theme

ANSI_RE = re.compile(r"\x1b\[[0-9;]*m")
BOX_H = "─"
BOX_V = "│"


def strip_ansi(text: str) -> str:
    return ANSI_RE.sub("", text)


def visible_len(text: str) -> int:
    return len(strip_ansi(text))


def _resolve(data: DashboardData, settings: Settings | None, usd_rub: float | None) -> tuple[Settings, str, float]:
    s = (settings or data.settings or Settings()).normalized()
    rate = float(usd_rub if usd_rub else (data.usd_rub or DEFAULT_USD_RUB))
    return s, s.language, rate


def _money(value: float | None, native: str, s: Settings, rate: float) -> str:
    """Convert ``value`` from ``native`` currency into the selected currency."""
    return fmt_money(convert_money(value, native, s.currency, rate), s.currency)


def _usd_cost(value_usd: float, s: Settings, rate: float) -> str:
    return _money(value_usd, "USD", s, rate)


# --------------------------------------------------------------------------
# small text helpers
# --------------------------------------------------------------------------


def _wrap_plain(text: str, width: int) -> list[str]:
    width = max(4, width)
    chunks: list[str] = []
    for raw_line in str(text).splitlines() or [""]:
        wrapped = textwrap.wrap(raw_line, width=width, break_long_words=True, break_on_hyphens=False)
        chunks.extend(wrapped or [""])
    return chunks


def _note_lines(texts: Iterable[str], th: Theme, width: int) -> list[str]:
    """Bullet-style notes wrapped to the terminal width."""
    out: list[str] = []
    limit = max(16, width - 6)
    for text in texts:
        for i, chunk in enumerate(_wrap_plain(text, limit)):
            prefix = "  ! " if i == 0 else "    "
            out.append(th.warn(prefix) + th.dim(chunk))
    return out


def _flow(
    prefix_styled: str,
    segments: list[tuple[str, str]],
    sep_plain: str,
    sep_styled: str,
    width: int,
    cont_indent: str,
    first_len: int | None = None,
) -> list[str]:
    """Lay pre-styled segments on one or more lines, separated by ``sep``."""
    lines: list[str] = []
    cur = prefix_styled
    cur_len = visible_len(prefix_styled) if first_len is None else first_len
    limit = width - 1
    has_item = False
    for plain, styled in segments:
        sep_len = len(sep_plain) if has_item else 0
        if has_item and cur_len + sep_len + len(plain) > limit:
            lines.append(cur)
            cur = cont_indent
            cur_len = len(cont_indent)
            has_item = False
            sep_len = 0
        if has_item:
            cur += sep_styled
            cur_len += sep_len
        cur += styled
        cur_len += len(plain)
        has_item = True
    lines.append(cur)
    return lines


# --------------------------------------------------------------------------
# header, tabs, section headings
# --------------------------------------------------------------------------


def _header(data: DashboardData, th: Theme, width: int, lang: str) -> list[str]:
    # Every line stays within width - 1 characters so terminals never
    # auto-wrap a frame at the last column.
    box_w = width - 1
    inner = box_w - 4
    stamp = t(lang, "updated", time=data.generated_at.strftime("%d.%m %H:%M:%S"))
    title = "● TOKEN METER"
    tagline = t(lang, "tagline")

    if len(title) + 2 + len(tagline) + 2 + len(stamp) <= inner:
        left = th.accent(title) + "  " + th.dim(tagline)
        left_len = len(title) + 2 + len(tagline)
    elif len(title) + 2 + len(stamp) <= inner:
        left = th.accent(title)
        left_len = len(title)
    else:
        stamp = data.generated_at.strftime("%H:%M:%S")
        left = th.accent("● METER")
        left_len = 7
    pad = max(1, inner - left_len - len(stamp))
    line = th.border(BOX_V) + " " + left + " " * pad + th.dim(stamp) + " " + th.border(BOX_V)
    return [
        th.border("╭" + BOX_H * (box_w - 2) + "╮"),
        line,
        th.border("╰" + BOX_H * (box_w - 2) + "╯"),
    ]


def _tabs(period: str, th: Theme, width: int, lang: str) -> str:
    items = periods(lang)
    parts: list[str] = []
    for i, (key, label) in enumerate(items, start=1):
        text = f" {i} {label} "
        parts.append(th.tab_active(text) if key == period else th.tab_idle(text))
    line = " " + " ".join(parts)
    if visible_len(line) > width - 1:
        # Very narrow terminal: keep only the numbers and the active label.
        short: list[str] = []
        for i, (key, label) in enumerate(items, start=1):
            text = f" {i} {label} " if key == period else f" {i} "
            short.append(th.tab_active(text) if key == period else th.tab_idle(text))
        line = " " + " ".join(short)
    return line


def _section(title: str, th: Theme, width: int, right_plain: str = "") -> str:
    label = f" {title} "
    right = f" {right_plain} " if right_plain else ""
    fill = width - 1 - len(label) - len(right)
    if fill < 3 and right:
        right = ""
        fill = width - 1 - len(label)
    line = th.section(label) + th.border(BOX_H * max(0, fill))
    if right:
        line += th.dim(right)
    return line


# --------------------------------------------------------------------------
# tokens summary and provider table
# --------------------------------------------------------------------------


def _summary_lines(data: DashboardData, th: Theme, width: int, s: Settings, lang: str, rate: float) -> tuple[list[str], list[str]]:
    """Return (total lines, optional breakdown lines)."""
    show_tokens = s.display in ("both", "tokens")
    show_money = s.display in ("both", "money")
    if not data.tokens:
        return [th.dim(t(lang, "empty.tokens"))], []

    total = TokenTotals()
    for provider in data.tokens:
        total.add(provider.totals)

    segments: list[tuple[str, str]] = []
    if show_tokens:
        tokens_text = f"{fmt_compact(total.total, lang)} {t(lang, 'tokens.word')}"
        segments.append((tokens_text, th.value(tokens_text)))
        requests_text = f"{fmt_int(total.requests)} {plural(lang, total.requests, 'requests')}"
        segments.append((requests_text, th.text(requests_text)))
    if show_money:
        if s.display == "money" or total.cost > 0:
            cost_text = _usd_cost(total.cost, s, rate)
            segments.append((cost_text, th.text(cost_text)))
    if not segments:
        segments.append(("—", th.dim("—")))
    total_lines = _flow(
        th.label(t(lang, "total")),
        segments,
        "  ·  ",
        th.dim("  ·  "),
        width,
        "         ",
    )

    breakdown_lines: list[str] = []
    if show_tokens and (total.input or total.output or total.cache_read or total.cache_write or total.reasoning):
        parts: list[tuple[str, str]] = []
        for key, value in (
            ("input", total.input),
            ("output", total.output),
            ("reasoning", total.reasoning),
            ("cache_read", total.cache_read),
            ("cache_write", total.cache_write),
        ):
            label = t(lang, "type." + key)
            number = fmt_compact(value, lang)
            plain = f"{label} {number}"
            parts.append((plain, th.label(label + " ") + th.text(number)))
        without = [p.name for p in data.tokens if not p.breakdown and p.totals.total > 0]
        if without:
            plain = t(lang, "without.names", names=", ".join(without))
            parts.append((plain, th.dim(plain)))
        breakdown_lines = _flow(
            th.label(t(lang, "breakdown")),
            parts,
            "  ·  ",
            th.dim("  ·  "),
            width,
            "            ",
        )
    return total_lines, breakdown_lines


PROVIDER_COLUMN_DEFS: list[tuple[str, int, str]] = [
    ("total", 11, "right"),
    ("requests", 9, "right"),
    ("input", 11, "right"),
    ("output", 11, "right"),
    ("cache_read", 11, "right"),
    ("cache_write", 10, "right"),
    ("cost", 10, "right"),
]
_DROP_ORDER_BOTH = ["cache_write", "cache_read", "cost", "input", "output"]
_DROP_ORDER_TOKENS = ["cache_write", "cache_read", "input", "output"]
_GAP = "  "


def _provider_columns(available: int, name_w: int, display: str) -> list[tuple[str, str, int, str]]:
    """Pick columns that fit into ``available`` characters (including gaps)."""
    if display == "money":
        keys = ["cost"]
        drop_order: list[str] = []
    elif display == "tokens":
        keys = ["total", "requests", "input", "output", "cache_read", "cache_write"]
        drop_order = list(_DROP_ORDER_TOKENS)
    else:
        keys = [key for key, _, _ in PROVIDER_COLUMN_DEFS]
        drop_order = list(_DROP_ORDER_BOTH)
    columns = [(key, "", width, align) for key, width, align in PROVIDER_COLUMN_DEFS if key in keys]
    for key in drop_order:
        need = name_w + sum(w + len(_GAP) for _, _, w, _ in columns)
        if need <= available:
            break
        columns = [c for c in columns if c[0] != key]
    return columns


def _provider_cell(provider: ProviderTokens, key: str, width: int, th: Theme, s: Settings, lang: str, rate: float) -> str:
    t_totals = provider.totals
    dash = th.dim(fit("—", width, "right"))
    if key == "total":
        return th.value(fit(fmt_compact(t_totals.total, lang), width, "right"))
    if key == "requests":
        return th.text(fit(fmt_int(t_totals.requests), width, "right"))
    if key in ("input", "output", "cache_read", "cache_write"):
        if not provider.breakdown:
            return dash
        return th.text(fit(fmt_compact(getattr(t_totals, key), lang), width, "right"))
    if key == "cost":
        if t_totals.cost > 0 or s.display == "money":
            return th.text(fit(_usd_cost(t_totals.cost, s, rate), width, "right"))
        return dash
    return ""


def _provider_table(data: DashboardData, th: Theme, width: int, s: Settings, lang: str, rate: float) -> list[str]:
    if not data.tokens:
        return []
    content = width - 2
    provider_head = t(lang, "col.provider")
    name_w = min(24, max(len(provider_head), *(len(p.name) for p in data.tokens)))
    columns = _provider_columns(content, name_w, s.display)
    used = name_w + sum(w + len(_GAP) for _, _, w, _ in columns)
    # Give unused room to the provider name column (up to 30 characters).
    if used < content:
        grow = min(30 - name_w, content - used)
        name_w += max(0, grow)

    header = " " + th.heading(fit(provider_head, name_w))
    for key, _, w, align in columns:
        header += _GAP + th.heading(fit(t(lang, "col." + ("tokens" if key == "total" else key)), w, align))
    lines = [header, " " + th.border(BOX_H * content)]
    for provider in data.tokens:
        row = " " + th.accent(fit(provider.name, name_w))
        for key, _, w, align in columns:
            row += _GAP + _provider_cell(provider, key, w, th, s, lang, rate)
        lines.append(row)
    return lines


def _provider_notes(data: DashboardData, lang: str, show_tokens: bool) -> list[str]:
    notes: list[str] = []
    for provider in data.tokens:
        if show_tokens and not provider.breakdown and provider.totals.total > 0:
            notes.append(t(lang, "note.no_breakdown", name=provider.name))
        if provider.note:
            notes.append(f"{provider.name}: {provider.note}")
    return notes


# --------------------------------------------------------------------------
# models
# --------------------------------------------------------------------------


def _model_rows(
    tokens: list[ProviderTokens], th: Theme, width: int, budget: int, s: Settings, lang: str, rate: float
) -> list[str]:
    show_tokens = s.display in ("both", "tokens")
    show_money = s.display in ("both", "money")
    providers = [p for p in tokens if p.models]
    if not providers:
        return [th.dim(t(lang, "no.models"))]
    if budget < 3:
        return [th.dim(t(lang, "no.room.models"))]

    content = width - 2
    total_w, req_w, cost_w = 11, 9, 10
    gaps = 0
    if show_tokens:
        gaps += 2 if not show_money else 3
    if show_money:
        if show_tokens:
            show_cost = content - (total_w + req_w + cost_w + 3 * len(_GAP)) >= 24
            if show_cost:
                gaps = 3
            else:
                gaps = 2
        else:
            show_cost = True
            gaps = 1
    else:
        show_cost = False
    fixed = (total_w if show_tokens else 0) + (req_w if show_tokens else 0) + (cost_w if show_cost else 0) + gaps * len(_GAP)
    model_w = max(8, content - fixed)

    header = " " + th.heading(fit(t(lang, "col.model"), model_w))
    if show_tokens:
        header += _GAP + th.heading(fit(t(lang, "col.tokens"), total_w, "right"))
        header += _GAP + th.heading(fit(t(lang, "col.requests"), req_w, "right"))
    if show_cost:
        header += _GAP + th.heading(fit(t(lang, "col.cost"), cost_w, "right"))

    entries: list[tuple[str, object]] = []
    for provider in providers:
        subtitle = "  " + th.accent(truncate(provider.name, content - 2))
        if provider.source:
            source = "  ·  " + provider.source
            if len(provider.name) + len(source) <= content:
                subtitle = "  " + th.accent(provider.name) + th.dim(source)
        entries.append(("provider", lambda s_=subtitle: s_))
        for usage in provider.models:
            t_totals = usage.totals

            def model_row(u=usage, tt=t_totals) -> str:
                row = " " + th.text(fit(u.model, model_w))
                if show_tokens:
                    row += _GAP + th.value(fit(fmt_compact(tt.total, lang), total_w, "right"))
                    row += _GAP + th.text(fit(fmt_int(tt.requests), req_w, "right"))
                if show_cost:
                    if tt.cost > 0 or s.display == "money":
                        row += _GAP + th.text(fit(_usd_cost(tt.cost, s, rate), cost_w, "right"))
                    else:
                        row += _GAP + th.dim(fit("—", cost_w, "right"))
                return row

            entries.append(("model", model_row))

    lines = [header, " " + th.border(BOX_H * content)]

    content_budget = budget - len(lines)
    if len(entries) <= content_budget:
        chosen = entries
        hidden_models = 0
    else:
        take = max(0, content_budget - 1)  # reserve one line for the "more" note
        chosen = entries[:take]
        # Never leave a provider subtitle without any of its models.
        while chosen and chosen[-1][0] == "provider":
            chosen.pop()
        hidden_models = sum(1 for kind, _ in entries[len(chosen):] if kind == "model")

    for _, render_row in chosen:
        lines.append(render_row())  # type: ignore[operator]
    if hidden_models:
        word = plural(lang, hidden_models, "models")
        text = t(lang, "more.models", n=hidden_models, word=word)
        lines.append(th.dim(fit(text, width - 1)))
    return lines


# --------------------------------------------------------------------------
# accounts
# --------------------------------------------------------------------------


def _account_card(account: AccountInfo, th: Theme, width: int, lang: str) -> list[str]:
    inner = width - 4
    name = truncate(account.name, max(4, width - 10))
    fill = max(0, width - 5 - len(name))
    top = th.border("╭─") + th.accent(" " + name + " ") + th.border(BOX_H * fill + "╮")
    bottom = th.border("╰" + BOX_H * (width - 2) + "╯")

    if not account.ok:
        rows: list[tuple[str, str, str]] = [
            (t(lang, "error"), account.error or t(lang, "unknown.error"), "warn")
        ]
    else:
        rows = [(line.label, line.value, line.tone) for line in account.lines]
        if not rows:
            rows = [(t(lang, "status"), t(lang, "no.data"), "dim")]

    label_w = min(22, max(len(label) for label, _, _ in rows))
    value_w = max(10, inner - label_w - 4)
    body: list[str] = []
    for label, value, tone in rows:
        chunks = _wrap_plain(value, value_w) or [""]
        for i, chunk in enumerate(chunks):
            lab = fit(label if i == 0 else "", label_w)
            val = fit(chunk, value_w)
            content = " " + th.label(lab) + "  " + th.tone(val, tone) + " "
            body.append(th.border(BOX_V) + content + th.border(BOX_V))
    return [top] + body + [bottom]


def _accounts_compact(data: DashboardData, th: Theme, width: int, lang: str) -> list[str]:
    """One line per account: fallback for short terminal windows."""
    lines = [_section(t(lang, "section.accounts"), th, width)]
    name_w = min(18, max([len(a.name) for a in data.accounts] + [len(t(lang, "col.provider"))]))
    value_w = max(10, width - 4 - name_w)
    for account in data.accounts:
        if account.ok and account.lines:
            first = account.lines[0]
            tone = first.tone
            plain = f"{first.label}: {first.value}"
        elif account.ok:
            tone, plain = "dim", t(lang, "no.data")
        else:
            tone, plain = "warn", t(lang, "error.prefix", err=account.error or t(lang, "unknown"))
        lines.append(
            " " + th.accent(fit(account.name, name_w)) + "  " + th.tone(truncate(plain, value_w), tone)
        )
    return lines


# --------------------------------------------------------------------------
# footer and full frame
# --------------------------------------------------------------------------


def _footer(data: DashboardData, th: Theme, width: int, lang: str) -> list[str]:
    full = t(lang, "footer.full")
    short = t(lang, "footer.short")
    out = [th.dim(full if len(full) <= width - 1 else short)]
    if data.warnings:
        out += _note_lines(data.warnings, th, width)
    return out


def render_dashboard(
    data: DashboardData,
    th: Theme,
    width: int = 116,
    height: int = 50,
    settings: Settings | None = None,
    usd_rub: float | None = None,
) -> list[str]:
    """Render the whole dashboard into a list of lines (no trailing newlines).

    The layout adapts to the window height: models are shown only when there
    is room, then the breakdown and notes are dropped on short windows, and
    as a last resort account cards turn into one-liners. The key hints in the
    footer are always kept.
    """
    width = max(56, int(width))
    height = max(12, int(height))
    s, lang, rate = _resolve(data, settings, usd_rub)
    show_tokens = s.display in ("both", "tokens")

    head = _header(data, th, width, lang) + [_tabs(data.period, th, width, lang)]
    period_text = period_label(data.period, lang).upper()
    heading_key = "section.cost" if s.display == "money" else "section.tokens"
    tokens_heading = _section(t(lang, heading_key, period=period_text), th, width)
    total_lines, breakdown_lines = _summary_lines(data, th, width, s, lang, rate)
    table = _provider_table(data, th, width, s, lang, rate)
    notes = _note_lines(_provider_notes(data, lang, show_tokens), th, width)
    rate_text = t(lang, "rate.note", rate=f"{rate:.2f}".replace(".", ","))
    accounts_full = _accounts_section_rate(data, th, width, lang, rate_text)
    accounts_compact = _accounts_compact(data, th, width, lang)
    footer = _footer(data, th, width, lang)

    def compose(model_lines, *, breakdown, notes_on, blanks, accounts):
        lines = list(head)
        if blanks:
            lines.append("")
        lines.append(tokens_heading)
        lines += total_lines
        if breakdown:
            lines += breakdown_lines
        if table:
            if blanks:
                lines.append("")
            lines += table
        if notes_on and notes:
            lines += notes
        if model_lines:
            if blanks:
                lines.append("")
            lines.append(_section(t(lang, "section.models"), th, width))
            lines += model_lines
        if blanks:
            lines.append("")
        lines += accounts
        if blanks:
            lines.append("")
        lines += footer
        return lines

    # 1. Full layout + models for whatever vertical space is left.
    base = compose(None, breakdown=True, notes_on=True, blanks=True, accounts=accounts_full)
    free = height - len(base) - 2  # blank line + "MODELS" heading
    lines = base
    if free >= 4:
        candidate = compose(
            _model_rows(data.tokens, th, width, free, s, lang, rate),
            breakdown=True,
            notes_on=True,
            blanks=True,
            accounts=accounts_full,
        )
        if len(candidate) <= height:
            lines = candidate

    # 2. Short window: drop details first, then blank separators, then card borders.
    if len(lines) > height:
        attempts = [
            dict(breakdown=False, notes_on=True, blanks=True, accounts=accounts_full),
            dict(breakdown=False, notes_on=False, blanks=True, accounts=accounts_full),
            dict(breakdown=False, notes_on=False, blanks=False, accounts=accounts_full),
            dict(breakdown=False, notes_on=False, blanks=False, accounts=accounts_compact),
        ]
        for options in attempts:
            lines = compose(None, **options)
            if len(lines) <= height:
                break

    # 3. Absolutely tiny window: never lose the key hints.
    if len(lines) > height:
        lines = lines[: height - 1] + [footer[0]]
    return lines


def _accounts_section_rate(data: DashboardData, th: Theme, width: int, lang: str, rate_text: str) -> list[str]:
    """Accounts section with the exchange rate in its heading (if it fits)."""
    accounts = list(data.accounts)
    lines = [_section(t(lang, "section.accounts"), th, width, right_plain=rate_text)]
    if not accounts:
        lines.append(th.dim(t(lang, "accounts.none")))
        return lines
    if width >= 108 and len(accounts) > 1:
        cw = (width - 3) // 2
        blank = " " * cw
        for i in range(0, len(accounts), 2):
            left = _account_card(accounts[i], th, cw, lang)
            right = _account_card(accounts[i + 1], th, cw, lang) if i + 1 < len(accounts) else []
            card_height = max(len(left), len(right))
            left = left + [blank] * (card_height - len(left))
            right = right + [blank] * (card_height - len(right))
            for l_line, r_line in zip(left, right):
                if r_line == blank:
                    lines.append(" " + l_line)
                else:
                    lines.append(" " + l_line + "  " + r_line)
    else:
        cw = width - 2
        for account in accounts:
            for line in _account_card(account, th, cw, lang):
                lines.append(" " + line)
    return lines


def render_message(
    title: str, message: str, th: Theme, width: int = 100, height: int = 30, hint: str = ""
) -> list[str]:
    """Simple full-screen message (loading, fatal error)."""
    width = max(56, int(width))
    box_w = width - 1
    inner = box_w - 4
    lines = [
        th.border("╭" + BOX_H * (box_w - 2) + "╮"),
        th.border(BOX_V) + " " + fit(th.accent("● TOKEN METER"), inner) + " " + th.border(BOX_V),
        th.border("╰" + BOX_H * (box_w - 2) + "╯"),
        "",
        "  " + th.heading(title),
        "",
    ]
    for chunk in _wrap_plain(message, inner - 2):
        lines.append("  " + th.text(chunk))
    if hint:
        lines.append("")
        lines.append("  " + th.dim(hint))
    return lines[: max(12, height)]
