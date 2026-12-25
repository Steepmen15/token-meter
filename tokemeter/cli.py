# -*- coding: utf-8 -*-
"""Command line entry point for Token Meter."""

from __future__ import annotations

import json
import os
import sys

from . import APP_NAME, __version__
from .app import DEFAULT_PERIOD, MeterApp, run_interactive, run_setup
from .dashboard import PERIOD_CHOICES, build_dashboard, dashboard_to_dict
from .i18n import t
from .settings import (
    apply_overrides,
    load_settings,
    save_settings,
    settings_complete,
    settings_path,
)
from .ui.render import render_dashboard
from .ui.terminal import terminal_size
from .ui.theme import Theme


def build_parser():
    import argparse

    parser = argparse.ArgumentParser(
        prog="token-meter",
        description="Token Meter — token usage and AI provider balances in the terminal.",
    )
    parser.add_argument(
        "--period",
        choices=PERIOD_CHOICES,
        default=DEFAULT_PERIOD,
        help="период по умолчанию: today, 7d, 30d или all (по умолчанию: 7d)",
    )
    parser.add_argument("--once", action="store_true", help="напечатать дашборд один раз и выйти")
    parser.add_argument("--json", action="store_true", help="вывести данные в JSON (подразумевает --once)")
    parser.add_argument(
        "--no-network",
        action="store_true",
        help="не обращаться к API провайдеров (только локальная база OpenCode)",
    )
    parser.add_argument("--no-color", action="store_true", help="отключить цвета")
    parser.add_argument(
        "--db",
        metavar="PATH",
        help="путь к opencode.db (по умолчанию — стандартный путь OpenCode)",
    )
    parser.add_argument(
        "--timeout", type=float, default=10.0, metavar="SEC", help="таймаут запросов к API, секунды"
    )
    parser.add_argument(
        "--ttl",
        type=float,
        default=30.0,
        metavar="SEC",
        help="сколько секунд кешировать ответы API при переключении периода",
    )
    parser.add_argument(
        "--refresh",
        type=float,
        default=0.0,
        metavar="SEC",
        help="автообновление каждые N секунд в интерактивном режиме (0 — выключено)",
    )
    parser.add_argument(
        "--width", type=int, default=0, help="ширина кадра в символах для --once (0 — по размеру окна)"
    )
    parser.add_argument(
        "--height", type=int, default=0, help="высота кадра в строках для --once (0 — без ограничения)"
    )
    parser.add_argument(
        "--setup",
        action="store_true",
        help="мастер первой настройки: язык, валюта, что показывать (токены/валюта/оба)",
    )
    parser.add_argument(
        "--set",
        dest="assignments",
        action="extend",
        nargs="+",
        default=None,
        metavar="KEY=VALUE",
        help="сохранить настройку без вопросов: language=ru|en, currency=USD|RUB, display=both|tokens|money",
    )
    parser.add_argument(
        "--needs-setup",
        action="store_true",
        help="ничего не выводить; код возврата 1, если настройки ещё не выбраны (для установщика и плагина)",
    )
    parser.add_argument(
        "--show-settings",
        action="store_true",
        help="напечатать текущие настройки в JSON и выйти (для плагина OpenCode)",
    )
    parser.add_argument("--version", action="version", version=f"{APP_NAME} {__version__}")
    return parser


def _safe_utf8() -> None:
    """Make Cyrillic output safe even when stdout uses a legacy code page."""
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass


def main(argv: list[str] | None = None) -> int:
    _safe_utf8()
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.needs_setup:
        return 0 if settings_complete() else 1

    settings = load_settings().normalized()

    if args.show_settings:
        payload = {
            "language": settings.language,
            "currency": settings.currency,
            "display": settings.display,
            "complete": settings_complete(),
            "path": str(settings_path()),
        }
        sys.stdout.write(json.dumps(payload, ensure_ascii=False) + "\n")
        return 0

    if args.assignments is not None:
        try:
            updated = apply_overrides(settings, args.assignments)
        except ValueError as exc:
            sys.stderr.write(f"Token Meter: {exc}\n")
            return 2
        path = save_settings(updated)
        if not args.setup:
            sys.stdout.write(t(updated.language, "setup.saved", path=str(path)) + "\n")
            return 0
        settings = updated

    if args.setup:
        color = not args.no_color and not os.environ.get("NO_COLOR") and bool(sys.stdout.isatty())
        return run_setup(settings, Theme(color))

    if args.json:
        data = build_dashboard(
            args.period,
            db_path=args.db,
            network=not args.no_network,
            timeout=args.timeout,
            settings=settings,
        )
        sys.stdout.write(json.dumps(dashboard_to_dict(data), ensure_ascii=False, indent=2) + "\n")
        return 0

    interactive = (
        not args.once
        and not args.json
        and sys.stdout.isatty()
        and sys.stdin.isatty()
    )

    if not interactive:
        # One-shot output: piped, redirected, or explicitly requested with --once.
        color = not args.no_color and not os.environ.get("NO_COLOR") and bool(sys.stdout.isatty())
        theme = Theme(color)
        data = build_dashboard(
            args.period,
            db_path=args.db,
            network=not args.no_network,
            timeout=args.timeout,
            settings=settings,
        )
        cols, _rows = terminal_size((112, 60))
        width = args.width or min(cols, 132)
        height = args.height or 10_000
        sys.stdout.write("\n".join(render_dashboard(data, theme, width=width, height=height)) + "\n")
        return 0

    color = not args.no_color and not os.environ.get("NO_COLOR")
    theme = Theme(color)
    app = MeterApp(
        period=args.period,
        db_path=args.db,
        network=not args.no_network,
        timeout=args.timeout,
        snapshot_ttl=args.ttl,
        refresh_interval=max(0.0, args.refresh),
        settings=settings,
    )
    return run_interactive(app, theme)


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
