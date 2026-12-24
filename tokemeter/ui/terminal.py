# -*- coding: utf-8 -*-
"""Terminal plumbing: ANSI setup, alternate screen, non-blocking keyboard input."""

from __future__ import annotations

import os
import shutil
import sys
import time
from typing import Optional

IS_WINDOWS = os.name == "nt"

if IS_WINDOWS:
    import msvcrt
else:  # pragma: no cover - POSIX only
    import select
    import termios
    import tty

_WIN_KEY_NAMES = {
    "H": "up",
    "P": "down",
    "K": "left",
    "M": "right",
    "S": "delete",
    "G": "home",
    "O": "end",
}

_POSIX_KEY_NAMES = {
    "\x1b[D": "left",
    "\x1b[C": "right",
    "\x1b[A": "up",
    "\x1b[B": "down",
    "\x1b[Z": "shift-tab",
    "\x1b[3~": "delete",
    "\x1b[H": "home",
    "\x1b[F": "end",
}


def enable_ansi() -> bool:
    """Turn on VT escape sequences in the Windows console.

    Windows 10+ conhost and Windows Terminal support ANSI codes, but conhost
    needs ENABLE_VIRTUAL_TERMINAL_PROCESSING to be set explicitly.
    """
    if not IS_WINDOWS:
        return True
    try:
        import ctypes

        kernel32 = ctypes.windll.kernel32
        handle = kernel32.GetStdHandle(-11)  # STD_OUTPUT_HANDLE
        mode = ctypes.c_uint32()
        if not kernel32.GetConsoleMode(handle, ctypes.byref(mode)):
            return False
        flag = 0x0004  # ENABLE_VIRTUAL_TERMINAL_PROCESSING
        if mode.value & flag:
            return True
        return bool(kernel32.SetConsoleMode(handle, mode.value | flag))
    except Exception:
        return False


def terminal_size(default: tuple[int, int] = (112, 50)) -> tuple[int, int]:
    size = shutil.get_terminal_size(default)
    return max(40, size.columns), max(10, size.lines)


class Screen:
    """Alternate screen buffer with a hidden cursor and flicker-free redraws."""

    def __init__(self, stream=None) -> None:
        self.stream = stream or sys.stdout

    def __enter__(self) -> "Screen":
        self.stream.write("\x1b[?1049h\x1b[?25l\x1b[2J\x1b[H")
        self.stream.flush()
        return self

    def __exit__(self, exc_type, exc, tb) -> bool:
        self.stream.write("\x1b[0m\x1b[?25h\x1b[?1049l")
        self.stream.flush()
        return False

    def draw(self, lines: list[str]) -> None:
        # \x1b[K erases the rest of every line, so shorter new lines never
        # leave fragments of the previous frame behind.
        frame = "\x1b[H" + "".join(line + "\x1b[K\r\n" for line in lines) + "\x1b[J"
        self.stream.write(frame)
        self.stream.flush()


class KeyReader:
    """Reads single key presses without blocking (msvcrt on Windows, termios elsewhere)."""

    def __init__(self) -> None:
        self._fd: int | None = None
        self._saved = None

    def __enter__(self) -> "KeyReader":
        if not IS_WINDOWS:
            self._fd = sys.stdin.fileno()
            self._saved = termios.tcgetattr(self._fd)
            tty.setcbreak(self._fd)
        return self

    def __exit__(self, exc_type, exc, tb) -> bool:
        if not IS_WINDOWS and self._fd is not None and self._saved is not None:
            termios.tcsetattr(self._fd, termios.TCSADRAIN, self._saved)
        return False

    def read(self, timeout: float = 0.25) -> Optional[str]:
        if IS_WINDOWS:
            return self._read_windows(timeout)
        return self._read_posix(timeout)

    # -- Windows -----------------------------------------------------------
    def _read_windows(self, timeout: float) -> Optional[str]:
        deadline = time.monotonic() + timeout
        while True:
            if msvcrt.kbhit():
                ch = msvcrt.getwch()
                if ch == "\x03":
                    raise KeyboardInterrupt
                if ch in ("\x00", "\xe0"):
                    code = msvcrt.getwch()
                    return _WIN_KEY_NAMES.get(code, "unknown")
                return ch
            if time.monotonic() >= deadline:
                return None
            time.sleep(0.02)

    # -- POSIX -------------------------------------------------------------
    def _read_posix(self, timeout: float) -> Optional[str]:  # pragma: no cover
        ready, _, _ = select.select([sys.stdin], [], [], timeout)
        if not ready:
            return None
        raw = os.read(self._fd, 1)
        if not raw:
            return None
        ch = raw.decode("utf-8", "replace")
        if ch == "\x03":
            raise KeyboardInterrupt
        if ch == "\x1b":
            seq = ch
            while len(seq) < 4:
                more, _, _ = select.select([sys.stdin], [], [], 0.02)
                if not more:
                    break
                raw = os.read(self._fd, 1)
                if not raw:
                    break
                seq += raw.decode("utf-8", "replace")
            if seq == "\x1b":
                return "esc"
            return _POSIX_KEY_NAMES.get(seq, "unknown")
        return ch
