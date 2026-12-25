# -*- coding: utf-8 -*-
"""Tiny stdlib HTTP JSON client with safe error messages."""

from __future__ import annotations

import json
import urllib.error
import urllib.request
from typing import Any

from ..config import USER_AGENT
from ..i18n import t


class HttpError(Exception):
    """HTTP request failed. The message never contains request headers or keys."""


def get_json(
    url: str,
    headers: dict[str, str] | None = None,
    timeout: float = 10.0,
    user_agent: str | None = None,
    lang: str = "ru",
) -> Any:
    request_headers = {"Accept": "application/json", "User-Agent": user_agent or USER_AGENT}
    if headers:
        request_headers.update(headers)
    req = urllib.request.Request(url, headers=request_headers, method="GET")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read().decode("utf-8", "replace")
            return json.loads(raw) if raw.strip() else None
    except urllib.error.HTTPError as exc:
        detail = ""
        try:
            body = exc.read().decode("utf-8", "replace")
            parsed = json.loads(body)
            if isinstance(parsed, dict):
                err = parsed.get("error")
                if isinstance(err, dict):
                    detail = str(err.get("message") or "")
                elif isinstance(err, str):
                    detail = err
                if not detail:
                    detail = str(parsed.get("message") or parsed.get("detail") or "")
            if not detail:
                detail = body
        except Exception:
            detail = ""
        detail = " ".join(detail.split())[:140]
        message = f"HTTP {exc.code}"
        if detail:
            message += f": {detail}"
        raise HttpError(message) from exc
    except urllib.error.URLError as exc:
        reason = getattr(exc, "reason", exc)
        raise HttpError(t(lang, "http.no_connection", reason=str(reason)[:100])) from exc
    except TimeoutError as exc:
        raise HttpError(t(lang, "http.timeout")) from exc
    except Exception as exc:  # noqa: BLE001
        raise HttpError(str(exc)[:140] or exc.__class__.__name__) from exc
