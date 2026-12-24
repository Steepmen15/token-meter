#!/usr/bin/env sh
# Token Meter launcher for Linux and macOS.
cd "$(dirname "$0")" || exit 1
if command -v python3 >/dev/null 2>&1; then
    exec python3 -m tokemeter "$@"
fi
exec python -m tokemeter "$@"
