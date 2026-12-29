# -*- coding: utf-8 -*-
"""Discovery of OpenCode data and provider credentials.

Nothing in this module prints or returns secrets to the UI.
Environment variables always take priority over OpenCode's own storage.
"""

from __future__ import annotations

import json
import os
import sqlite3
from pathlib import Path
from typing import Any

from . import __version__

USER_AGENT = f"TokenMeter/{__version__}"

PROVIDER_NAMES = {
    "rusapi": "rusAPI",
    "tokenaut": "Tokenaut",
    "openrouter": "OpenRouter",
    "opencode": "OpenCode Zen",
    "opencode-go": "OpenCode Go",
    "google": "Google Gemini",
    "gemini": "Google Gemini",
    "anthropic": "Anthropic",
    "openai": "OpenAI",
    "deepseek": "DeepSeek",
    "moonshotai": "Moonshot AI",
    "xai": "xAI",
    "mistral": "Mistral AI",
    "groq": "Groq",
    "together": "Together AI",
    "togetherai": "Together AI",
    "fireworks": "Fireworks AI",
    "perplexity": "Perplexity",
    "cerebras": "Cerebras",
    "deepinfra": "DeepInfra",
    "azure": "Azure OpenAI",
    "amazon-bedrock": "Amazon Bedrock",
    "github-copilot": "GitHub Copilot",
    "zhipuai": "Z.ai",
    "alibaba": "Alibaba (Qwen)",
    "cohere": "Cohere",
}

DEFAULT_RUSAPI_BASE_URL = "https://rusapix.ru/v1"
GEMINI_USAGE_URL = "https://aistudio.google.com/usage"
OPENCODE_ZEN_CONSOLE_URL = "https://opencode.ai/console"


def provider_display_name(provider_id: str) -> str:
    key = (provider_id or "").strip().lower()
    if key in PROVIDER_NAMES:
        return PROVIDER_NAMES[key]
    return provider_id or "unknown"


def opencode_config_dir() -> Path:
    override = os.environ.get("OPENCODE_CONFIG_DIR")
    if override:
        return Path(override).expanduser()
    return Path.home() / ".config" / "opencode"


def opencode_data_dir() -> Path:
    xdg = os.environ.get("XDG_DATA_HOME")
    if xdg:
        return Path(xdg).expanduser() / "opencode"
    return Path.home() / ".local" / "share" / "opencode"


def opencode_db_path() -> Path:
    override = os.environ.get("OPENCODE_DB")
    if override:
        return Path(override).expanduser()
    return opencode_data_dir() / "opencode.db"


def load_opencode_config() -> dict[str, Any]:
    """Read the global OpenCode config (opencode.json). Returns {} if absent."""
    for name in ("opencode.json", "opencode.jsonc"):
        path = opencode_config_dir() / name
        if not path.exists():
            continue
        try:
            text = path.read_text(encoding="utf-8")
            return json.loads(text)
        except Exception:
            # Minimal JSONC tolerance: drop full-line // comments and trailing commas.
            try:
                cleaned_lines = []
                for line in text.splitlines():
                    if line.lstrip().startswith("//"):
                        continue
                    cleaned_lines.append(line)
                cleaned = "\n".join(cleaned_lines)
                import re

                cleaned = re.sub(r",\s*([}\]])", r"\1", cleaned)
                return json.loads(cleaned)
            except Exception:
                return {}
    return {}


def _provider_tables(cfg: dict[str, Any]) -> list[dict[str, Any]]:
    """Return provider maps from both OpenCode config layouts.

    OpenCode 1.x keeps custom providers in ``provider`` (credentials under
    ``options``); OpenCode 2.x uses ``providers`` (credentials under
    ``settings``). Both are read so keys are found in either format.
    """
    tables: list[dict[str, Any]] = []
    for key in ("provider", "providers"):
        table = cfg.get(key)
        if isinstance(table, dict):
            tables.append(table)
    return tables


def _provider_credentials(entry: Any) -> dict[str, Any]:
    """Flatten options/settings of a provider entry (apiKey, baseURL, …)."""
    if not isinstance(entry, dict):
        return {}
    merged: dict[str, Any] = {}
    for section in ("options", "settings"):
        part = entry.get(section)
        if isinstance(part, dict):
            merged.update(part)
    for direct in ("apiKey", "baseURL"):
        value = entry.get(direct)
        if direct not in merged and isinstance(value, str):
            merged[direct] = value
    return merged


def _config_api_key(cfg: dict[str, Any], provider_ids: tuple[str, ...]) -> str | None:
    """Return a non-empty apiKey for one of ``provider_ids`` from opencode.json."""
    for table in _provider_tables(cfg):
        for provider_id in provider_ids:
            key = _provider_credentials(table.get(provider_id)).get("apiKey")
            if isinstance(key, str) and key.strip():
                return key.strip()
    return None


def _connect_readonly(db_path: Path | str) -> sqlite3.Connection:
    path = Path(db_path)
    uri = "file:" + path.as_posix() + "?mode=ro"
    con = sqlite3.connect(uri, uri=True, timeout=5)
    con.row_factory = sqlite3.Row
    return con


def load_credential_rows(db_path: Path | str, integration_id: str) -> list[dict[str, Any]]:
    """Return parsed credential rows for one integration, active first.

    Returns [] when the database or the credential table does not exist.
    """
    path = Path(db_path)
    if not path.exists():
        return []
    rows: list[dict[str, Any]] = []
    try:
        con = _connect_readonly(path)
        try:
            cur = con.execute(
                "select label, value, active from credential "
                "where integration_id = ? order by active desc, time_updated desc",
                (integration_id,),
            )
            for row in cur.fetchall():
                try:
                    parsed = json.loads(row["value"])
                except Exception:
                    continue
                if isinstance(parsed, dict):
                    rows.append({"label": row["label"], "active": bool(row["active"]), "data": parsed})
        finally:
            con.close()
    except sqlite3.Error:
        return []
    return rows


def read_openrouter_key(db_path: Path | str | None = None) -> str | None:
    env_key = os.environ.get("OPENROUTER_API_KEY")
    if env_key:
        return env_key.strip()
    rows = load_credential_rows(db_path or opencode_db_path(), "openrouter")
    for row in rows:
        if not row["active"]:
            continue
        key = row["data"].get("key")
        if isinstance(key, str) and key:
            return key
    return _config_api_key(load_opencode_config(), ("openrouter",))


def read_opencode_zen_credentials(db_path: Path | str | None = None) -> dict[str, Any] | None:
    """Return {'token', 'org_id', 'server', 'email', 'expires'} or None."""
    env_token = os.environ.get("OPENCODE_ZEN_TOKEN")
    if env_token:
        return {
            "token": env_token.strip(),
            "org_id": os.environ.get("OPENCODE_ZEN_ORG_ID"),
            "server": os.environ.get("OPENCODE_ZEN_SERVER", OPENCODE_ZEN_CONSOLE_URL),
            "email": None,
            "expires": None,
        }
    rows = load_credential_rows(db_path or opencode_db_path(), "opencode")
    for row in rows:
        if not row["active"]:
            continue
        data = row["data"]
        token = data.get("access")
        if not isinstance(token, str) or not token:
            continue
        if str(data.get("type", "")).lower() == "api" and "access" not in data:
            continue
        meta = data.get("metadata") if isinstance(data.get("metadata"), dict) else {}
        return {
            "token": token,
            "org_id": meta.get("orgID") or meta.get("orgId"),
            "server": meta.get("server") or OPENCODE_ZEN_CONSOLE_URL,
            "email": meta.get("email") or row["label"],
            "expires": data.get("expires"),
        }
    return None


def read_opencode_zen_refresh_token(db_path: Path | str | None = None) -> str | None:
    rows = load_credential_rows(db_path or opencode_db_path(), "opencode")
    for row in rows:
        if not row["active"]:
            continue
        refresh = row["data"].get("refresh")
        if isinstance(refresh, str) and refresh:
            return refresh
    return None


def read_rusapi_credentials(
    db_path: Path | str | None = None,
) -> tuple[str | None, str | None]:
    """Return (base_url, api_key). Values come from env or OpenCode's opencode.json."""
    env_key = os.environ.get("RUSAPI_API_KEY")
    env_base = os.environ.get("RUSAPI_BASE_URL")
    base: str | None = None
    key: str | None = None
    cfg = load_opencode_config()
    for table in _provider_tables(cfg):
        credentials = _provider_credentials(table.get("rusapi"))
        if not base and isinstance(credentials.get("baseURL"), str) and credentials["baseURL"]:
            base = credentials["baseURL"]
        if not key and isinstance(credentials.get("apiKey"), str) and credentials["apiKey"].strip():
            key = credentials["apiKey"].strip()
    return (env_base or base or DEFAULT_RUSAPI_BASE_URL), (env_key or key)


def has_gemini_key(db_path: Path | str | None = None) -> bool:
    if os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY"):
        return True
    rows = load_credential_rows(db_path or opencode_db_path(), "google")
    if any(row["active"] and isinstance(row["data"].get("key"), str) and row["data"].get("key") for row in rows):
        return True
    return _config_api_key(load_opencode_config(), ("google", "gemini")) is not None


def connected_provider_ids(db_path: Path | str | None = None) -> set[str]:
    """Provider ids that have a key, a sign-in or a config entry.

    Sources: environment variables, ``opencode.json`` → ``provider`` and active
    rows of the ``credential`` table. Nothing secret is returned — only ids.
    """
    ids: set[str] = set()
    env_map = (
        ("OPENROUTER_API_KEY", "openrouter"),
        ("OPENCODE_ZEN_TOKEN", "opencode"),
        ("OPENCODE_API_KEY", "opencode"),
        ("RUSAPI_API_KEY", "rusapi"),
        ("GEMINI_API_KEY", "google"),
        ("GOOGLE_API_KEY", "google"),
        ("OPENAI_API_KEY", "openai"),
        ("ANTHROPIC_API_KEY", "anthropic"),
        ("DEEPSEEK_API_KEY", "deepseek"),
    )
    for env_name, pid in env_map:
        if os.environ.get(env_name):
            ids.add(pid)

    cfg = load_opencode_config()
    for providers in _provider_tables(cfg):
        for pid in providers:
            if isinstance(pid, str) and pid.strip():
                ids.add(pid.strip())

    path = Path(db_path) if db_path else opencode_db_path()
    if path.exists():
        try:
            con = _connect_readonly(path)
            try:
                names = {row[0] for row in con.execute("select name from sqlite_master where type='table'")}
                if "credential" in names:
                    for (integration,) in con.execute(
                        "select distinct integration_id from credential where active = 1"
                    ):
                        if isinstance(integration, str) and integration and not integration.startswith("mcp_"):
                            ids.add(integration)
            finally:
                con.close()
        except sqlite3.Error:
            pass
    return ids
