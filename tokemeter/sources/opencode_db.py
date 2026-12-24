# -*- coding: utf-8 -*-
"""Token usage from the local OpenCode database.

OpenCode 2.x stores messages in ``session_message`` (JSON in ``data``) and
per-session totals in ``session_v2``. Each assistant message carries its own
token counters, which lets us group usage by provider, model and date.
OpenCode 1.x used a ``message`` table with a similar JSON shape; it is
supported as a fallback.
"""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path

from ..config import provider_display_name
from ..model import ModelUsage, ProviderTokens, TokenTotals


def _int(value: object) -> int:
    try:
        return int(value or 0)
    except (TypeError, ValueError):
        return 0


def _float(value: object) -> float:
    try:
        return float(value or 0.0)
    except (TypeError, ValueError):
        return 0.0


def _extract_message(record: dict) -> dict | None:
    """Normalise one assistant message from either DB schema."""
    tokens = record.get("tokens")
    if not isinstance(tokens, dict):
        return None
    cache = tokens.get("cache") if isinstance(tokens.get("cache"), dict) else {}
    model = record.get("model") if isinstance(record.get("model"), dict) else {}
    provider_id = model.get("providerID") or record.get("providerID") or "unknown"
    model_id = model.get("id") or record.get("modelID") or "unknown"
    time_obj = record.get("time") if isinstance(record.get("time"), dict) else {}
    created = _int(time_obj.get("created"))
    return {
        "provider_id": str(provider_id),
        "model_id": str(model_id),
        "created_ms": created,
        "input": _int(tokens.get("input")),
        "output": _int(tokens.get("output")),
        "reasoning": _int(tokens.get("reasoning")),
        "cache_read": _int(cache.get("read")),
        "cache_write": _int(cache.get("write")),
        "cost": _float(record.get("cost")),
    }


def collect_opencode_usage(
    db_path: Path | str,
    start_ms: int | None = None,
) -> tuple[list[ProviderTokens], list[str]]:
    """Aggregate assistant-message usage from OpenCode's SQLite database.

    Returns (providers, warnings). Missing database / schema yields a warning
    instead of an exception so the rest of the dashboard still works.
    """
    path = Path(db_path)
    warnings: list[str] = []
    if not path.exists():
        return [], [f"База OpenCode не найдена: {path}"]

    try:
        con = sqlite3.connect("file:" + path.as_posix() + "?mode=ro", uri=True, timeout=5)
    except sqlite3.Error as exc:
        return [], [f"Не удалось открыть базу OpenCode: {exc}"]

    messages: list[dict] = []
    try:
        tables = {row[0] for row in con.execute("select name from sqlite_master where type='table'")}
        if "session_message" in tables:
            rows = con.execute("select data from session_message where type = 'assistant'").fetchall()
        elif "message" in tables:
            rows = con.execute("select data from message").fetchall()
        else:
            rows = []
            warnings.append("В базе OpenCode не найдена таблица сообщений (неподдерживаемая версия).")
        for (raw,) in rows:
            try:
                record = json.loads(raw)
            except Exception:
                continue
            if not isinstance(record, dict):
                continue
            if "role" in record and record.get("role") != "assistant":
                continue
            msg = _extract_message(record)
            if msg is None:
                continue
            has_tokens = msg["input"] or msg["output"] or msg["cache_read"] or msg["cache_write"]
            if not has_tokens:
                continue
            if start_ms is not None:
                if not msg["created_ms"] or msg["created_ms"] < start_ms:
                    continue
            messages.append(msg)
    except sqlite3.Error as exc:
        warnings.append(f"Ошибка чтения базы OpenCode: {exc}")
    finally:
        con.close()

    # provider_id -> model_id -> TokenTotals
    grouped: dict[str, dict[str, TokenTotals]] = {}
    for msg in messages:
        provider_map = grouped.setdefault(msg["provider_id"], {})
        totals = provider_map.setdefault(msg["model_id"], TokenTotals())
        totals.add_message(
            msg["input"],
            msg["output"],
            msg["reasoning"],
            msg["cache_read"],
            msg["cache_write"],
            msg["cost"],
        )

    providers: list[ProviderTokens] = []
    for provider_id, models_map in grouped.items():
        provider_total = TokenTotals()
        model_rows: list[ModelUsage] = []
        for model_id, totals in models_map.items():
            provider_total.add(totals)
            model_rows.append(ModelUsage(model=model_id, totals=totals))
        model_rows.sort(key=lambda m: (-m.totals.total, m.model))
        providers.append(
            ProviderTokens(
                provider_id=provider_id,
                name=provider_display_name(provider_id),
                source="OpenCode DB",
                totals=provider_total,
                models=model_rows,
                breakdown=True,
            )
        )
    providers.sort(key=lambda p: (-p.totals.total, p.name))
    return providers, warnings
