# -*- coding: utf-8 -*-
"""First-run setup wizard and the in-dashboard settings menu.

Both screens are pure state machines: ``handle_key`` changes state and
``render_*`` returns styled lines, so they work with the same ANSI renderer as
the dashboard and are easy to test without a terminal.
"""

from __future__ import annotations

from typing import Optional

from ..formatting import fit, truncate
from ..i18n import STRINGS, t
from ..settings import CURRENCIES, DISPLAY_MODES, LANGUAGES, Settings
from .render import BOX_H, BOX_V, render_message, visible_len
from .theme import Theme

WIZARD_STEPS = ("language", "currency", "display")
WIZARD_OPTIONS: dict[str, tuple[tuple[str, str], ...]] = {
    "language": (("ru", "opt.lang.ru"), ("en", "opt.lang.en")),
    "currency": (("USD", "opt.currency.USD"), ("RUB", "opt.currency.RUB")),
    "display": (("both", "opt.display.both"), ("tokens", "opt.display.tokens"), ("money", "opt.display.money")),
}
MENU_ROWS: tuple[tuple[str, tuple[str, ...], str, str], ...] = (
    ("language", LANGUAGES, "menu.language", "value.language."),
    ("currency", CURRENCIES, "menu.currency", "value.currency."),
    ("display", DISPLAY_MODES, "menu.display", "value.display."),
)


def _option_text(step: str, value: str) -> str:
    """Option label; language names are shown the same in both languages."""
    for option, key in WIZARD_OPTIONS[step]:
        if option == value:
            return STRINGS["ru"].get(key, key) if step == "language" else key
    return value


class SetupWizard:
    """Three questions: language, currency, what to show in the usage report."""

    def __init__(self, settings: Optional[Settings] = None, allow_cancel: bool = False) -> None:
        base = (settings or Settings()).normalized()
        self.values = {"language": base.language, "currency": base.currency, "display": base.display}
        self.step = 0
        self.finished = False
        self.cancelled = False
        self.allow_cancel = allow_cancel

    @property
    def settings(self) -> Settings:
        return Settings(**self.values).normalized()

    @property
    def current_step(self) -> str:
        return WIZARD_STEPS[self.step]

    def handle_key(self, key: Optional[str]) -> str:
        if key is None or self.finished:
            return "idle"
        if key in ("esc", "q", "Q", "й", "Й"):
            if self.allow_cancel:
                self.cancelled = True
                self.finished = True
                return "cancel"
            return "idle"
        if key in ("backspace", "left", "shift-tab"):
            if self.step > 0:
                self.step -= 1
                return "redraw"
            return "idle"
        if key in ("1", "2", "3"):
            options = WIZARD_OPTIONS[self.current_step]
            index = int(key) - 1
            if index >= len(options):
                return "idle"
            self.values[self.current_step] = options[index][0]
            if self.step + 1 >= len(WIZARD_STEPS):
                self.finished = True
                return "done"
            self.step += 1
            return "redraw"
        return "idle"


class SettingsMenu:
    """Menu opened with S: pick a row with Up/Down, change it with Left/Right."""

    def __init__(self, settings: Optional[Settings] = None) -> None:
        base = (settings or Settings()).normalized()
        self.original = base
        self.values = {"language": base.language, "currency": base.currency, "display": base.display}
        self.row = 0
        self.done = False
        self.saved = False
        self.cancelled = False

    @property
    def settings(self) -> Settings:
        return Settings(**self.values).normalized()

    def handle_key(self, key: Optional[str]) -> str:
        if key is None or self.done:
            return "idle"
        field = MENU_ROWS[self.row][0]
        options = MENU_ROWS[self.row][1]
        if key == "up":
            self.row = (self.row - 1) % len(MENU_ROWS)
            return "redraw"
        if key in ("down", "tab"):
            self.row = (self.row + 1) % len(MENU_ROWS)
            return "redraw"
        if key in ("left", "right", "space"):
            step = -1 if key == "left" else 1
            index = options.index(self.values[field]) if self.values[field] in options else 0
            self.values[field] = options[(index + step) % len(options)]
            return "redraw"
        if key in ("enter", "s", "S", "ы", "Ы"):
            self.done = True
            self.saved = True
            return "save"
        if key in ("esc", "q", "Q", "й", "Й"):
            self.done = True
            self.cancelled = True
            return "cancel"
        return "idle"


def _frame_head(title: str, th: Theme, width: int, lang: str) -> list[str]:
    box_w = width - 1
    inner = box_w - 4
    left = th.accent("● TOKEN METER") + "  " + th.dim(title)
    left_len = len("● TOKEN METER") + 2 + len(title)
    if left_len > inner:
        left = th.accent("● TOKEN METER")
        left_len = len("● TOKEN METER")
    return [
        th.border("╭" + BOX_H * (box_w - 2) + "╮"),
        th.border(BOX_V) + " " + fit(left, inner + (left_len - visible_len(left))) + " " + th.border(BOX_V),
        th.border("╰" + BOX_H * (box_w - 2) + "╯"),
    ]


def _center_pad(text: str, width: int, th: Theme) -> str:
    return text


def render_wizard(wizard: SetupWizard, th: Theme, width: int = 100, height: int = 30) -> list[str]:
    width = max(56, int(width))
    box_w = width - 1
    inner = box_w - 4
    step = wizard.current_step
    # The first question is bilingual; later questions use the chosen language.
    lang = "ru" if step == "language" else wizard.values["language"]

    title = t(lang if step != "language" else "ru", "wizard.title")
    counter = t(lang, "wizard.step", n=wizard.step + 1, total=len(WIZARD_STEPS))
    question = (
        t("ru", "wizard.language.question")
        if step == "language"
        else t(lang, "wizard." + step + ".question")
    )

    lines = [
        th.border("╭" + BOX_H * (box_w - 2) + "╮"),
        th.border(BOX_V) + " " + th.accent("● TOKEN METER") + "  " + th.dim(title) + " " + th.border(BOX_V),
        th.border("╰" + BOX_H * (box_w - 2) + "╯"),
        "",
        "  " + th.label(counter) + th.dim("  ·  " + " → ".join(
            t(lang, "menu." + name) for name in WIZARD_STEPS[: wizard.step + 1]
        )),
        "",
        "  " + th.heading(question),
        "",
    ]
    current = wizard.values[step]
    for index, (value, key) in enumerate(WIZARD_OPTIONS[step], start=1):
        label = STRINGS["ru"].get(key, key) if step == "language" else t(lang, key)
        is_current = value == current
        marker = "●" if is_current else "○"
        row = f"   {index}   {marker}  {label}"
        lines.append((th.tab_active(row) if is_current else th.text(row)).rstrip())

    note_key = "wizard." + step + ".note"
    if step != "language":
        note = t(lang, note_key)
        for chunk in _wrap(note, max(20, width - 8)):
            lines.append("    " + th.dim(chunk))
    lines.append("")
    lines.append("  " + th.dim(t(lang, "wizard.nav")))
    if wizard.allow_cancel:
        lines.append("  " + th.dim("Esc — " + ("отмена" if lang == "ru" else "cancel")))
    if len(lines) > height:
        lines = lines[: max(0, height - 1)] + [th.dim("  " + t(lang, "wizard.nav"))]
    return lines[:height]


def render_settings_menu(menu: SettingsMenu, th: Theme, width: int = 100, height: int = 30) -> list[str]:
    width = max(56, int(width))
    box_w = width - 1
    inner = box_w - 4
    settings = menu.settings
    lang = settings.language
    title = "TOKEN METER  ·  " + t(lang, "menu.title")
    lines = [
        th.border("╭" + BOX_H * (box_w - 2) + "╮"),
        th.border(BOX_V) + " " + fit(th.accent("● " + title), inner) + " " + th.border(BOX_V),
        th.border("╰" + BOX_H * (box_w - 2) + "╯"),
        "",
    ]
    longest_label = max(len(t(lang, row[2])) for row in MENU_ROWS)
    label_w = min(longest_label, max(14, width - 30))
    for index, (field, options, label_key, value_prefix) in enumerate(MENU_ROWS):
        selected = index == menu.row
        label = fit(t(lang, label_key), label_w)
        value = t(lang, value_prefix + menu.values[field])
        current_label = t(lang, value_prefix + menu.values[field])
        arrows = "  ‹ ›" if selected else ""
        marker = "▸ " if selected else "  "
        plain_len = 4 + label_w + 2 + len(value) + len(arrows)
        room = width - 3
        if plain_len > room:
            value = truncate(value, max(4, len(value) - (plain_len - room)))
        if selected:
            row = "  " + th.accent(marker + label) + "  " + th.value(value) + th.dim(arrows)
        else:
            row = "  " + th.text(marker + label) + "  " + th.text(value)
        lines.append(row)
    lines.append("")
    for chunk in _wrap(t(lang, "menu.note"), max(20, width - 6)):
        lines.append("  " + th.dim(chunk))
    lines.append("")
    lines.append("  " + th.label(t(lang, "menu.nav")))
    if len(lines) > height:
        lines = lines[: max(0, height - 1)] + [th.dim("  " + t(lang, "menu.nav"))]
    return lines[:height]


def _wrap(text: str, width: int) -> list[str]:
    import textwrap

    width = max(8, width)
    out: list[str] = []
    for raw in str(text).splitlines() or [""]:
        out.extend(textwrap.wrap(raw, width=width, break_long_words=True) or [""])
    return out


def render_loading(settings: Settings, th: Theme, width: int, height: int) -> list[str]:
    lang = settings.language
    return render_message(t(lang, "loading.title"), t(lang, "loading.text"), th, width=width, height=height)
