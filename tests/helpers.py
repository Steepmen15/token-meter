# -*- coding: utf-8 -*-
"""Shared helpers for tests: temporary OpenCode databases."""

from __future__ import annotations

import json
import sqlite3
from datetime import datetime
from pathlib import Path


def make_message(
    provider: str = "rusapi",
    model: str = "deepseek/deepseek-v4.1-flash-1214",
    created: datetime | None = None,
    input: int = 100,
    output: int = 20,
    reasoning: int = 0,
    cache_read: int = 0,
    cache_write: int = 0,
    cost: float = 0.0,
) -> dict:
    record: dict = {
        "role": "assistant",
        "model": {"id": model, "providerID": provider},
        "cost": cost,
        "tokens": {
            "input": input,
            "output": output,
            "reasoning": reasoning,
            "cache": {"read": cache_read, "write": cache_write},
        },
    }
    if created is not None:
        record["time"] = {"created": int(created.timestamp() * 1000)}
    return record


def create_db(path: Path | str, rows: list[tuple[str, dict]], schema: str = "v2") -> Path:
    """Create a minimal OpenCode database.

    ``rows`` is a list of (type, record) pairs. For the v2 schema the record
    goes into ``session_message.data`` with the given type; for the legacy
    schema everything goes into ``message.data``.
    """
    path = Path(path)
    con = sqlite3.connect(str(path))
    try:
        if schema == "v2":
            con.execute("create table session_message (id integer primary key, type text, data text)")
            for i, (kind, record) in enumerate(rows):
                con.execute(
                    "insert into session_message (id, type, data) values (?, ?, ?)",
                    (i + 1, kind, json.dumps(record)),
                )
        else:
            con.execute("create table message (id text primary key, data text)")
            for i, (_kind, record) in enumerate(rows):
                con.execute(
                    "insert into message (id, data) values (?, ?)",
                    (f"m{i}", json.dumps(record)),
                )
        con.commit()
    finally:
        con.close()
    return path
