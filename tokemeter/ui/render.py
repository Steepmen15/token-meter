# -*- coding: utf-8 -*-
"""Pure rendering: DashboardData -> list of styled text lines.

There is no I/O in this module, so the layout can be tested in isolation
(see ``tests/test_render.py``) and reused by other front-ends.
"""

from __future__ import annotations

import re
import textwrap
from typing import Callable, Iterable

from ..dashboard import PERIODS, PERIOD_LABELS
from ..formatting import fit, fmt_compact, fmt_int, fmt_money, plural_ru, truncate
from ..model import AccountInfo, DashboardData, ProviderTokens, TokenTotals
from .theme import Theme

ANSI_RE = re.compile(r"\x1b\[[0-9;]*m")
BOX_H = "─"
BOX_V = "│"


def strip_ansi(text: str) -> str:
    return ANSI_RE.sub("", text)


def visible_len(text: str) -> int:
    return len(strip_ansi(text))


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
) -> list[str]:
    """Lay pre-styled segments on one or more lines, separated by ``sep``."""
    lines: list[str] = []
    cur = prefix_styled
    cur_len = visible_len(prefix_styled)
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


def _header(data: DashboardData, th: Theme, width: int) -> list[str]:
    # Every line stays within width - 1 characters so terminals never
    # auto-wrap a frame at the last column.
    box_w = width - 1
    inner = box_w - 4
    stamp = "обновлено " + data.generated_at.strftime("%d.%m %H:%M:%S")
    title = "● TOKEN METER"
    tagline = "расход токенов и балансы AI-провайдеров"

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


def _tabs(period: str, th: Theme, width: int) -> str:
    parts: list[str] = []
    for i, (key, label) in enumerate(PERIODS, start=1):
        text = f" {i} {label} "
        parts.append(th.tab_active(text) if key == period else th.tab_idle(text))
    line = " " + " ".join(parts)
    if visible_len(line) > width - 1:
        # Very narrow terminal: keep only the numbers and the active label.
        short: list[str] = []
        for i, (key, label) in enumerate(PERIODS, start=1):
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


def _summary_lines(data: DashboardData, th: Theme, width: int) -> tuple[list[str], list[str]]:
    """Return (total lines, optional breakdown lines)."""
    if not data.tokens:
        return [th.dim("  За выбранный период токенов пока нет.")], []

    total = TokenTotals()
    for provider in data.tokens:
        total.add(provider.totals)

    segments: list[tuple[str, str]] = [
        (f"{fmt_compact(total.total)} токенов", th.value(f"{fmt_compact(total.total)} токенов")),
        (
            f"{fmt_int(total.requests)} {plural_ru(total.requests, 'запрос', 'запроса', 'запросов')}",
            th.text(f"{fmt_int(total.requests)} {plural_ru(total.requests, 'запрос', 'запроса', 'запросов')}"),
        ),
    ]
    if total.cost > 0:
        segments.append((fmt_money(total.cost), th.text(fmt_money(total.cost))))
    total_lines = _flow(
        th.label("  Итого  "),
        segments,
        "  ·  ",
        th.dim("  ·  "),
        width,
        "         ",
    )

    breakdown_lines: list[str] = []
    if total.input or total.output or total.cache_read or total.cache_write or total.reasoning:
        parts: list[tuple[str, str]] = []
        for label, value in (
            ("вход", total.input),
            ("выход", total.output),
            ("рассуждения", total.reasoning),
            ("кэш: чтение", total.cache_read),
            ("запись", total.cache_write),
        ):
            plain = f"{label} {fmt_compact(value)}"
            parts.append((plain, th.label(label + " ") + th.text(fmt_compact(value))))
        without = [p.name for p in data.tokens if not p.breakdown and p.totals.total > 0]
        if without:
            plain = "(без " + ", ".join(without) + ")"
            parts.append((plain, th.dim(plain)))
        breakdown_lines = _flow(
            th.label("  Разбивка  "),
            parts,
            "  ·  ",
            th.dim("  ·  "),
            width,
            "            ",
        )
    return total_lines, breakdown_lines


PROVIDER_COLUMNS: list[tuple[str, str, int, str]] = [
    ("total", "ТОКЕНЫ", 11, "right"),
    ("requests", "ЗАПРОСОВ", 9, "right"),
    ("input", "ВХОД", 11, "right"),
    ("output", "ВЫХОД", 11, "right"),
    ("cache_read", "КЭШ ЧТ.", 11, "right"),
    ("cache_write", "КЭШ ЗАП.", 10, "right"),
    ("cost", "СТОИМОСТЬ", 10, "right"),
]
_DROP_ORDER = ["cache_write", "cache_read", "cost", "input", "output"]
_GAP = "  "


def _provider_columns(available: int, name_w: int) -> list[tuple[str, str, int, str]]:
    """Pick columns that fit into ``available`` characters (including gaps)."""
    columns = list(PROVIDER_COLUMNS)
    for key in _DROP_ORDER:
        need = name_w + sum(w + len(_GAP) for _, _, w, _ in columns)
        if need <= available:
            break
        columns = [c for c in columns if c[0] != key]
    return columns


def _provider_cell(provider: ProviderTokens, key: str, width: int, th: Theme) -> str:
    t = provider.totals
    dash = th.dim(fit("—", width, "right"))
    if key == "total":
        return th.value(fit(fmt_compact(t.total), width, "right"))
    if key == "requests":
        return th.text(fit(fmt_int(t.requests), width, "right"))
    if key in ("input", "output", "cache_read", "cache_write"):
        if not provider.breakdown:
            return dash
        return th.text(fit(fmt_compact(getattr(t, key)), width, "right"))
    if key == "cost":
        if t.cost > 0:
            return th.text(fit(fmt_money(t.cost), width, "right"))
        return dash
    return ""


def _provider_table(data: DashboardData, th: Theme, width: int) -> list[str]:
    if not data.tokens:
        return []
    content = width - 2
    name_w = min(24, max(len("ПРОВАЙДЕР"), *(len(p.name) for p in data.tokens)))
    columns = _provider_columns(content, name_w)
    used = name_w + sum(w + len(_GAP) for _, _, w, _ in columns)
    # Give unused room to the provider name column (up to 30 characters).
    if used < content:
        grow = min(30 - name_w, content - used)
        name_w += max(0, grow)

    header = " " + th.heading(fit("ПРОВАЙДЕР", name_w))
    for _, title, w, align in columns:
        header += _GAP + th.heading(fit(title, w, align))
    lines = [header, " " + th.border(BOX_H * content)]
    for provider in data.tokens:
        row = " " + th.accent(fit(provider.name, name_w))
        for key, _, w, align in columns:
            row += _GAP + _provider_cell(provider, key, w, th)
        lines.append(row)
    return lines


def _provider_notes(data: DashboardData) -> list[str]:
    notes: list[str] = []
    for provider in data.tokens:
        if not provider.breakdown and provider.totals.total > 0:
            notes.append(
                f"{provider.name}: только общее число токенов — без разбивки по моделям и типам."
            )
        if provider.note:
            notes.append(f"{provider.name}: {provider.note}")
    return notes


# --------------------------------------------------------------------------
# models
# --------------------------------------------------------------------------


def _model_rows(
    tokens: list[ProviderTokens], th: Theme, width: int, budget: int
) -> list[str]:
    providers = [p for p in tokens if p.models]
    if not providers:
        return [th.dim("  По моделям данных нет.")]
    if budget < 3:
        return [th.dim("  Не хватает высоты окна — увеличьте окно, чтобы увидеть модели.")]

    content = width - 2
    total_w, req_w, cost_w = 11, 9, 10
    show_cost = content - (total_w + req_w + cost_w + 3 * len(_GAP)) >= 24
    fixed = total_w + req_w + (cost_w if show_cost else 0) + (3 if show_cost else 2) * len(_GAP)
    model_w = content - fixed

    header = " " + th.heading(fit("МОДЕЛЬ", model_w))
    header += _GAP + th.heading(fit("ТОКЕНЫ", total_w, "right"))
    header += _GAP + th.heading(fit("ЗАПРОСОВ", req_w, "right"))
    if show_cost:
        header += _GAP + th.heading(fit("СТОИМОСТЬ", cost_w, "right"))

    entries: list[tuple[str, Callable[[], str]]] = []
    for provider in providers:
        subtitle = "  " + th.accent(truncate(provider.name, content - 2))
        if provider.source:
            source = "  ·  " + provider.source
            if len(provider.name) + len(source) <= content:
                subtitle = "  " + th.accent(provider.name) + th.dim(source)
        entries.append(("provider", lambda s=subtitle: s))
        for usage in provider.models:
            t = usage.totals

            def model_row(u=usage, tt=t) -> str:
                row = " " + th.text(fit(u.model, model_w))
                row += _GAP + th.value(fit(fmt_compact(tt.total), total_w, "right"))
                row += _GAP + th.text(fit(fmt_int(tt.requests), req_w, "right"))
                if show_cost:
                    if tt.cost > 0:
                        row += _GAP + th.text(fit(fmt_money(tt.cost), cost_w, "right"))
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

    lines.extend(render() for _, render in chosen)
    if hidden_models:
        text = (
            f"  … ещё {hidden_models} "
            f"{plural_ru(hidden_models, 'модель', 'модели', 'моделей')} — увеличьте окно"
        )
        lines.append(th.dim(fit(text, width - 1)))
    return lines


# --------------------------------------------------------------------------
# accounts
# --------------------------------------------------------------------------


def _account_card(account: AccountInfo, th: Theme, width: int) -> list[str]:
    inner = width - 4
    name = truncate(account.name, max(4, width - 10))
    fill = max(0, width - 5 - len(name))
    top = th.border("╭─") + th.accent(" " + name + " ") + th.border(BOX_H * fill + "╮")
    bottom = th.border("╰" + BOX_H * (width - 2) + "╯")

    if not account.ok:
        rows: list[tuple[str, str, str]] = [("Ошибка", account.error or "неизвестная ошибка", "warn")]
    else:
        rows = [(line.label, line.value, line.tone) for line in account.lines]
        if not rows:
            rows = [("Статус", "нет данных", "dim")]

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


def _accounts_section(data: DashboardData, th: Theme, width: int) -> list[str]:
    accounts = list(data.accounts)
    lines = [_section("АККАУНТЫ И БАЛАНСЫ", th, width)]
    if not accounts:
        lines.append(th.dim("  Аккаунты не настроены."))
        return lines

    if width >= 108 and len(accounts) > 1:
        cw = (width - 3) // 2
        blank = " " * cw
        for i in range(0, len(accounts), 2):
            left = _account_card(accounts[i], th, cw)
            right = _account_card(accounts[i + 1], th, cw) if i + 1 < len(accounts) else []
            height = max(len(left), len(right))
            left = left + [blank] * (height - len(left))
            right = right + [blank] * (height - len(right))
            for l_line, r_line in zip(left, right):
                if r_line == blank:
                    lines.append(" " + l_line)
                else:
                    lines.append(" " + l_line + "  " + r_line)
    else:
        cw = width - 2
        for account in accounts:
            for line in _account_card(account, th, cw):
                lines.append(" " + line)
    return lines


def _accounts_compact(data: DashboardData, th: Theme, width: int) -> list[str]:
    """One line per account: fallback for short terminal windows."""
    lines = [_section("АККАУНТЫ И БАЛАНСЫ", th, width)]
    name_w = min(18, max([len(a.name) for a in data.accounts] + [len("ПРОВАЙДЕР")]))
    value_w = max(10, width - 4 - name_w)
    for account in data.accounts:
        if account.ok and account.lines:
            first = account.lines[0]
            tone = first.tone
            plain = f"{first.label}: {first.value}"
        elif account.ok:
            tone, plain = "dim", "нет данных"
        else:
            tone, plain = "warn", "ошибка: " + (account.error or "неизвестно")
        lines.append(
            " " + th.accent(fit(account.name, name_w)) + "  " + th.tone(truncate(plain, value_w), tone)
        )
    return lines


# --------------------------------------------------------------------------
# footer and full frame
# --------------------------------------------------------------------------


def _footer(data: DashboardData, th: Theme, width: int) -> list[str]:
    full = "  1–4 — период  ·  ←/→ — переключение  ·  R — обновить  ·  Q — выход"
    short = "  1–4 период · ←/→ · R обновить · Q выход"
    out = [th.dim(full if len(full) <= width - 1 else short)]
    if data.warnings:
        out += _note_lines(data.warnings, th, width)
    return out


def render_dashboard(data: DashboardData, th: Theme, width: int = 116, height: int = 50) -> list[str]:
    """Render the whole dashboard into a list of lines (no trailing newlines).

    The layout adapts to the window height: models are shown only when there
    is room, then the breakdown and notes are dropped on short windows, and
    as a last resort account cards turn into one-liners. The key hints in the
    footer are always kept.
    """
    width = max(56, int(width))
    height = max(12, int(height))

    head = _header(data, th, width) + [_tabs(data.period, th, width)]
    tokens_heading = _section(
        "ТОКЕНЫ ЗА ПЕРИОД · " + PERIOD_LABELS.get(data.period, data.period).upper(), th, width
    )
    total_lines, breakdown_lines = _summary_lines(data, th, width)
    table = _provider_table(data, th, width)
    notes = _note_lines(_provider_notes(data), th, width)
    accounts_full = _accounts_section(data, th, width)
    accounts_compact = _accounts_compact(data, th, width)
    footer = _footer(data, th, width)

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
            lines.append(_section("МОДЕЛИ", th, width))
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
    free = height - len(base) - 2  # blank line + "МОДЕЛИ" heading
    lines = base
    if free >= 4:
        candidate = compose(
            _model_rows(data.tokens, th, width, free),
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
