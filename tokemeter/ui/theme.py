# -*- coding: utf-8 -*-
"""ANSI colour palette. With ``enabled=False`` every method returns plain text."""

from __future__ import annotations

import os

RESET = "\x1b[0m"


class Theme:
    """Styles text for a 256-colour terminal (Windows Terminal, conhost, xterm)."""

    def __init__(self, enabled: bool = True) -> None:
        self.enabled = enabled

    @classmethod
    def for_stream(cls, stream, no_color: bool = False) -> "Theme":
        """Colour only for a real terminal, and never when NO_COLOR is set."""
        if no_color or os.environ.get("NO_COLOR"):
            return cls(False)
        try:
            is_tty = bool(stream.isatty())
        except Exception:
            is_tty = False
        return cls(is_tty)

    def _paint(self, text: object, *codes: str) -> str:
        s = str(text)
        if not self.enabled or not s:
            return s
        return "\x1b[" + ";".join(codes) + "m" + s + RESET

    # brand / chrome
    def accent(self, text: object) -> str:
        return self._paint(text, "1", "38;5;39")

    def section(self, text: object) -> str:
        return self._paint(text, "1", "38;5;39")

    def border(self, text: object) -> str:
        return self._paint(text, "38;5;238")

    # text
    def bold(self, text: object) -> str:
        return self._paint(text, "1")

    def value(self, text: object) -> str:
        return self._paint(text, "1", "38;5;255")

    def text(self, text: object) -> str:
        return self._paint(text, "38;5;252")

    def label(self, text: object) -> str:
        return self._paint(text, "38;5;250")

    def dim(self, text: object) -> str:
        return self._paint(text, "38;5;244")

    def good(self, text: object) -> str:
        return self._paint(text, "38;5;42")

    def warn(self, text: object) -> str:
        return self._paint(text, "38;5;214")

    def bad(self, text: object) -> str:
        return self._paint(text, "38;5;203")

    def heading(self, text: object) -> str:
        return self._paint(text, "1", "38;5;250")

    # tabs
    def tab_active(self, text: object) -> str:
        return self._paint(text, "1", "38;5;16", "48;5;39")

    def tab_idle(self, text: object) -> str:
        return self._paint(text, "38;5;250")

    def tone(self, text: object, tone: str) -> str:
        """Apply one of the AccountLine tone names: normal/good/warn/dim."""
        if tone == "good":
            return self.good(text)
        if tone == "warn":
            return self.warn(text)
        if tone == "dim":
            return self.dim(text)
        return self.text(text)
