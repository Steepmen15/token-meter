# -*- coding: utf-8 -*-
"""Application state and the interactive terminal loop."""

from __future__ import annotations

import sys
import time
from datetime import datetime
from pathlib import Path
from typing import Optional

from .dashboard import (
    PERIOD_CHOICES,
    AccountSnapshot,
    build_dashboard,
    collect_accounts,
)
from .i18n import t
from .model import DashboardData
from .settings import Settings, load_settings, save_settings, settings_complete
from .ui.render import render_dashboard, render_message
from .ui.setup import SettingsMenu, SetupWizard, render_loading, render_settings_menu, render_wizard
from .ui.terminal import KeyReader, Screen, enable_ansi, terminal_size
from .ui.theme import Theme

DEFAULT_PERIOD = "7d"


class MeterApp:
    """Holds the selected period, the online snapshot and the latest dashboard."""

    def __init__(
        self,
        period: str = DEFAULT_PERIOD,
        db_path: Path | str | None = None,
        network: bool = True,
        timeout: float = 10.0,
        snapshot_ttl: float = 30.0,
        refresh_interval: float = 0.0,
        settings: Optional[Settings] = None,
    ) -> None:
        if period not in PERIOD_CHOICES:
            period = DEFAULT_PERIOD
        self.period = period
        self.db_path = db_path
        self.network = network
        self.timeout = timeout
        self.snapshot_ttl = snapshot_ttl
        self.refresh_interval = refresh_interval
        self.settings = (settings or Settings()).normalized()
        self.menu: SettingsMenu | None = None
        self.snapshot: AccountSnapshot | None = None
        self.data: DashboardData | None = None
        self.error: str | None = None

    def load(self, force: bool = False, now: datetime | None = None) -> None:
        """Refresh the dashboard. Online calls are cached for ``snapshot_ttl`` seconds."""
        now = now or datetime.now()
        try:
            fresh = (
                not force
                and self.snapshot is not None
                and (time.monotonic() - self.snapshot.fetched_at) < self.snapshot_ttl
            )
            if not fresh:
                self.snapshot = collect_accounts(
                    db_path=self.db_path,
                    network=self.network,
                    timeout=self.timeout,
                    settings=self.settings,
                )
            self.data = build_dashboard(
                self.period,
                db_path=self.db_path,
                now=now,
                snapshot=self.snapshot,
                settings=self.settings,
            )
            self.error = None
        except Exception as exc:  # noqa: BLE001 - shown in the UI instead of a traceback
            self.data = None
            self.error = f"{exc.__class__.__name__}: {exc}"

    # -- key handling ------------------------------------------------------
    def handle_key(self, key: Optional[str]) -> str:
        """Apply one key press. Returns 'quit', 'redraw' or 'idle'."""
        if key is None:
            return "idle"
        if self.menu is not None:
            return self._handle_menu_key(key)
        if key in ("s", "S", "ы", "Ы"):
            self.menu = SettingsMenu(self.settings)
            return "redraw"
        if key in ("q", "Q", "й", "Й", "esc"):
            return "quit"
        if key in ("r", "R", "к", "К"):
            self.load(force=True)
            return "redraw"
        if key in ("1", "2", "3", "4"):
            period = PERIOD_CHOICES[int(key) - 1]
            if period != self.period:
                self.period = period
                self.load()
            return "redraw"
        if key in ("right", "tab"):
            self._shift_period(1)
            return "redraw"
        if key in ("left", "shift-tab"):
            self._shift_period(-1)
            return "redraw"
        return "idle"

    def _handle_menu_key(self, key: str) -> str:
        menu = self.menu
        if menu is None:
            return "idle"
        action = menu.handle_key(key)
        if action == "save":
            self.settings = menu.settings
            self.menu = None
            try:
                save_settings(self.settings)
            except OSError:
                pass
            self.load(force=True)
            return "redraw"
        if action == "cancel":
            self.menu = None
            return "redraw"
        return "redraw" if action == "redraw" else "idle"

    def _shift_period(self, step: int) -> None:
        index = (PERIOD_CHOICES.index(self.period) + step) % len(PERIOD_CHOICES)
        period = PERIOD_CHOICES[index]
        if period != self.period:
            self.period = period
            self.load()


def _frame(app: MeterApp, theme: Theme, width: int, height: int) -> list[str]:
    lang = app.settings.language
    if app.menu is not None:
        return render_settings_menu(app.menu, theme, width=width, height=height)
    if app.data is not None:
        return render_dashboard(app.data, theme, width=width, height=height)
    if app.error:
        return render_message(
            t(lang, "error.title"),
            app.error,
            theme,
            width=width,
            height=height,
            hint=t(lang, "hint.retry"),
        )
    return render_loading(app.settings, theme, width=width, height=height)


def _run_wizard(screen: Screen, keys: KeyReader, theme: Theme, settings: Settings, allow_cancel: bool) -> SetupWizard:
    wizard = SetupWizard(settings, allow_cancel=allow_cancel)
    width, height = terminal_size()
    screen.draw(render_wizard(wizard, theme, width, height))
    while not wizard.finished:
        key = keys.read(0.2)
        action = wizard.handle_key(key)
        width, height = terminal_size()
        if action == "redraw":
            screen.draw(render_wizard(wizard, theme, width, height))
    return wizard


def run_setup(settings: Optional[Settings] = None, theme: Optional[Theme] = None) -> int:
    """Standalone ``--setup``: ask three questions, save, exit."""
    theme = theme or Theme(False)
    lang = (settings or Settings()).language
    if not (sys.stdout.isatty() and sys.stdin.isatty()):
        print(t(lang, "setup.need_tty"))
        return 2
    enable_ansi()
    with Screen() as screen, KeyReader() as keys:
        wizard = _run_wizard(screen, keys, theme, settings or Settings(), allow_cancel=True)
    if wizard.cancelled:
        return 1
    path = save_settings(wizard.settings)
    print(t(wizard.settings.language, "setup.saved", path=str(path)))
    return 0


def run_interactive(app: MeterApp, theme: Theme, setup_required: Optional[bool] = None) -> int:
    """Run the full-screen interactive dashboard until the user quits."""
    enable_ansi()
    try:
        with Screen() as screen, KeyReader() as keys:
            width, height = terminal_size()
            need_setup = (not settings_complete()) if setup_required is None else setup_required
            if need_setup:
                wizard = _run_wizard(screen, keys, theme, app.settings, allow_cancel=False)
                app.settings = wizard.settings
                try:
                    save_settings(app.settings)
                except OSError:
                    pass
            screen.draw(render_loading(app.settings, theme, width, height))
            app.load(force=True)
            dirty = True
            last_size = (width, height)
            last_auto = time.monotonic()
            while True:
                width, height = terminal_size()
                if dirty or (width, height) != last_size:
                    screen.draw(_frame(app, theme, width, height))
                    dirty = False
                    last_size = (width, height)
                key = keys.read(0.2)
                action = app.handle_key(key)
                if action == "quit":
                    break
                if action == "redraw":
                    dirty = True
                if app.refresh_interval > 0 and time.monotonic() - last_auto >= app.refresh_interval:
                    app.load(force=True)
                    dirty = True
                    last_auto = time.monotonic()
    except KeyboardInterrupt:
        pass
    return 0
