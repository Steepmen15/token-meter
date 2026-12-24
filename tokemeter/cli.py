# -*- coding: utf-8 -*-
"""Command line entry point for Token Meter."""

from __future__ import annotations

import json
import os
import sys

from . import APP_NAME, __version__
from .app import DEFAULT_PERIOD, MeterApp, run_interactive
from .dashboard import PERIOD_CHOICES, build_dashboard, dashboard_to_dict
from .ui.render import render_dashboard
from .ui.terminal import terminal_size
from .ui.theme import Theme


def build_parser():
    import argparse

    parser = argparse.ArgumentParser(
        prog="token-meter",
        description="Token Meter — расход токенов и балансы AI-провайдеров в терминале.",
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

    if args.json:
        data = build_dashboard(
            args.period, db_path=args.db, network=not args.no_network, timeout=args.timeout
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
            args.period, db_path=args.db, network=not args.no_network, timeout=args.timeout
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
    )
    return run_interactive(app, theme)


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
