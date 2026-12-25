# -*- coding: utf-8 -*-
"""Discovery of OpenCode data and provider credentials.

Nothing in this module prints or returns secrets to the UI.
Environment variables always take priority over OpenCode's own storage.
"""

from __future__ import annotations

import base64
import gzip
import json
import os
import sqlite3
from pathlib import Path
from typing import Any

from . import __version__

USER_AGENT = f"TokenMeter/{__version__}"

PROVIDER_NAMES = {
    "rusapi": "rusAPI",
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
    return None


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
    providers = cfg.get("provider") if isinstance(cfg.get("provider"), dict) else {}
    rusapi = providers.get("rusapi") if isinstance(providers.get("rusapi"), dict) else {}
    options = rusapi.get("options") if isinstance(rusapi.get("options"), dict) else {}
    if isinstance(options.get("baseURL"), str):
        base = options["baseURL"]
    if isinstance(options.get("apiKey"), str):
        key = options["apiKey"]
    return (env_base or base or DEFAULT_RUSAPI_BASE_URL), (env_key or key)


def has_gemini_key(db_path: Path | str | None = None) -> bool:
    if os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY"):
        return True
    rows = load_credential_rows(db_path or opencode_db_path(), "google")
    return any(row["active"] and isinstance(row["data"].get("key"), str) and row["data"].get("key") for row in rows)


def _catalog_from_value(raw: Any) -> list[dict[str, str]]:
    """Decode one models.dev catalog record stored in OpenCode's ``kv`` table.

    OpenCode 2.x keeps the catalog gzip-compressed and base64-encoded in the
    ``base`` field of the JSON value; older builds stored the provider list as
    plain JSON. Anything unexpected is ignored.
    """
    try:
        outer = json.loads(raw) if isinstance(raw, (str, bytes)) else raw
    except Exception:
        return []
    data: Any = outer
    if isinstance(outer, dict) and isinstance(outer.get("base"), str):
        try:
            data = json.loads(gzip.decompress(base64.b64decode(outer["base"])))
        except Exception:
            return []
    if not isinstance(data, list):
        return []
    providers: list[dict[str, str]] = []
    for item in data:
        if not isinstance(item, dict):
            continue
        info = item.get("info") if isinstance(item.get("info"), dict) else {}
        pid = info.get("id")
        if not isinstance(pid, str) or not pid.strip():
            continue
        name = info.get("name") if isinstance(info.get("name"), str) and info.get("name").strip() else pid
        providers.append({"id": pid.strip(), "name": name.strip()})
    return providers


def load_provider_catalog(db_path: Path | str | None = None) -> list[tuple[str, str]]:
    """All providers OpenCode knows about as ``[(id, name), ...]``.

    Reads the models.dev catalog cached in OpenCode's ``kv`` table. When the
    database or the cache is missing, falls back to the built-in list of
    providers that Token Meter can recognise (so the tab is never empty).
    """
    path = Path(db_path) if db_path else opencode_db_path()
    found: dict[str, str] = {}
    if path.exists():
        try:
            con = _connect_readonly(path)
            try:
                rows = con.execute(
                    "select value from kv where key like 'models-dev:%:catalog'"
                ).fetchall()
            finally:
                con.close()
            for row in rows:
                for item in _catalog_from_value(row["value"]):
                    found.setdefault(item["id"], item["name"])
        except (sqlite3.Error, TypeError, KeyError):
            found = {}
    if not found:
        seen_names: set[str] = set()
        for pid, name in PROVIDER_NAMES.items():
            key = name.lower()
            if key in seen_names:
                continue
            seen_names.add(key)
            found[pid] = name
    return sorted(found.items(), key=lambda pair: pair[1].lower())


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
    providers = cfg.get("provider") if isinstance(cfg.get("provider"), dict) else {}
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
