# -*- coding: utf-8 -*-
"""User settings: interface language, currency and what to show.

Settings are stored in one small JSON file in the user's config folder, so
they survive reinstalling or moving the program. They can be changed later
from the in-app settings menu (key S in the dashboard) or with
``python -m tokemeter --set key=value``.
"""

from __future__ import annotations

import json
import os
from dataclasses import dataclass
from pathlib import Path

LANGUAGES = ("ru", "en")
CURRENCIES = ("USD", "RUB")
DISPLAY_MODES = ("both", "tokens", "money")

DEFAULTS = {"language": "ru", "currency": "USD", "display": "both"}


@dataclass(frozen=True)
class Settings:
    language: str = "ru"
    currency: str = "USD"
    display: str = "both"

    def normalized(self) -> "Settings":
        """Return a copy where every unknown value is replaced by the default."""
        lang = self.language if self.language in LANGUAGES else DEFAULTS["language"]
        currency = self.currency.upper() if self.currency.upper() in CURRENCIES else DEFAULTS["currency"]
        display = self.display if self.display in DISPLAY_MODES else DEFAULTS["display"]
        return Settings(language=lang, currency=currency, display=display)


def settings_path() -> Path:
    """Path to ``config.json``. ``TOKEN_METER_CONFIG`` overrides the folder."""
    override = os.environ.get("TOKEN_METER_CONFIG")
    if override:
        path = Path(override).expanduser()
        return path if path.suffix.lower() == ".json" else path / "config.json"
    if os.name == "nt":
        base = os.environ.get("APPDATA")
        root = Path(base) if base else Path.home() / "AppData" / "Roaming"
    else:
        base = os.environ.get("XDG_CONFIG_HOME")
        root = Path(base) if base else Path.home() / ".config"
    return root / "token-meter" / "config.json"


def config_dir() -> Path:
    return settings_path().parent


def load_settings(path: Path | str | None = None) -> Settings:
    """Read settings from disk. Missing or broken files give the defaults."""
    file = Path(path) if path is not None else settings_path()
    try:
        raw = json.loads(file.read_text(encoding="utf-8"))
    except Exception:
        return Settings()
    if not isinstance(raw, dict):
        return Settings()
    return Settings(
        language=str(raw.get("language", DEFAULTS["language"])).lower(),
        currency=str(raw.get("currency", DEFAULTS["currency"])).upper(),
        display=str(raw.get("display", DEFAULTS["display"])).lower(),
    ).normalized()


def save_settings(settings: Settings, path: Path | str | None = None) -> Path:
    """Write settings atomically and return the file path."""
    file = Path(path) if path is not None else settings_path()
    file.parent.mkdir(parents=True, exist_ok=True)
    data = {
        "language": settings.language,
        "currency": settings.currency,
        "display": settings.display,
    }
    tmp = file.with_suffix(file.suffix + ".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    os.replace(tmp, file)
    return file


def settings_complete(path: Path | str | None = None) -> bool:
    """True when the first-run setup has already been finished."""
    file = Path(path) if path is not None else settings_path()
    try:
        raw = json.loads(file.read_text(encoding="utf-8"))
    except Exception:
        return False
    if not isinstance(raw, dict):
        return False
    return all(raw.get(key) in allowed for key, allowed in (
        ("language", LANGUAGES),
        ("currency", CURRENCIES),
        ("display", DISPLAY_MODES),
    ))


_LANGUAGE_ALIASES = {
    "ru": "ru", "rus": "ru", "russian": "ru", "рус": "ru", "русский": "ru", "ru-ru": "ru",
    "en": "en", "eng": "en", "english": "en", "англ": "en", "английский": "en", "en-us": "en",
}
_CURRENCY_ALIASES = {
    "usd": "USD", "$": "USD", "dollar": "USD", "dollars": "USD", "доллар": "USD", "доллары": "USD",
    "rub": "RUB", "rur": "RUB", "₽": "RUB", "ruble": "RUB", "rubles": "RUB", "рубль": "RUB", "рубли": "RUB",
}
_DISPLAY_ALIASES = {
    "both": "both", "all": "both", "оба": "both", "вместе": "both", "токены и валюта": "both",
    "tokens": "tokens", "token": "tokens", "токены": "tokens", "только токены": "tokens",
    "money": "money", "currency": "money", "валюта": "money", "только валюта": "money",
}


def parse_choice(field: str, value: str) -> str:
    """Normalise a human-entered value for one settings field."""
    key = str(value).strip().lower().replace("ё", "е")
    if field == "language" and key in _LANGUAGE_ALIASES:
        return _LANGUAGE_ALIASES[key]
    if field == "currency" and key in _CURRENCY_ALIASES:
        return _CURRENCY_ALIASES[key]
    if field == "display" and key in _DISPLAY_ALIASES:
        return _DISPLAY_ALIASES[key]
    raise ValueError(f"Unknown {field}: {value!r}")


def apply_overrides(settings: Settings, assignments: list[str]) -> Settings:
    """Apply ``key=value`` pairs (from ``--set``) to a copy of the settings."""
    values = {
        "language": settings.language,
        "currency": settings.currency,
        "display": settings.display,
    }
    for item in assignments or []:
        if "=" not in item:
            raise ValueError(f"Expected key=value, got {item!r}")
        key, _, raw = item.partition("=")
        key = key.strip().lower()
        if key not in values:
            raise ValueError(f"Unknown setting: {key!r} (use language, currency or display)")
        values[key] = parse_choice(key, raw)
    return Settings(**values)
