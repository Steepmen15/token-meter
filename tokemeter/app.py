# -*- coding: utf-8 -*-
"""Application state and the interactive terminal loop."""

from __future__ import annotations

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
from .model import DashboardData
from .ui.render import render_dashboard, render_message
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
    ) -> None:
        if period not in PERIOD_CHOICES:
            period = DEFAULT_PERIOD
        self.period = period
        self.db_path = db_path
        self.network = network
        self.timeout = timeout
        self.snapshot_ttl = snapshot_ttl
        self.refresh_interval = refresh_interval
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
                    db_path=self.db_path, network=self.network, timeout=self.timeout
                )
            self.data = build_dashboard(
                self.period, db_path=self.db_path, now=now, snapshot=self.snapshot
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

    def _shift_period(self, step: int) -> None:
        index = (PERIOD_CHOICES.index(self.period) + step) % len(PERIOD_CHOICES)
        period = PERIOD_CHOICES[index]
        if period != self.period:
            self.period = period
            self.load()


def _frame(app: MeterApp, theme: Theme, width: int, height: int) -> list[str]:
    if app.data is not None:
        return render_dashboard(app.data, theme, width=width, height=height)
    if app.error:
        return render_message(
            "Не удалось построить дашборд",
            app.error,
            theme,
            width=width,
            height=height,
            hint="R — повторить  ·  Q — выход",
        )
    return render_message(
        "Загрузка данных…",
        "Читаю базу OpenCode и опрашиваю провайдеров",
        theme,
        width=width,
        height=height,
    )


def run_interactive(app: MeterApp, theme: Theme) -> int:
    """Run the full-screen interactive dashboard until the user quits."""
    enable_ansi()
    try:
        with Screen() as screen, KeyReader() as keys:
            width, height = terminal_size()
            screen.draw(
                render_message(
                    "Загрузка данных…",
                    "Читаю базу OpenCode и опрашиваю провайдеров",
                    theme,
                    width=width,
                    height=height,
                )
            )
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
