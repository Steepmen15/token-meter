# -*- coding: utf-8 -*-
"""Allow running as ``python -m tokemeter``."""

from .cli import main

if __name__ == "__main__":
    raise SystemExit(main())
