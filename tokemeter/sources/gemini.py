# -*- coding: utf-8 -*-
"""Google Gemini: API keys do not expose remaining quota or usage.

We only report whether a key is configured and point the user to AI Studio,
where Google shows usage and rate limits. Token counts for Gemini calls made
through OpenCode still come from the local OpenCode database.
"""

from __future__ import annotations

from ..config import GEMINI_USAGE_URL
from ..model import AccountInfo, AccountLine


def gemini_account(has_key: bool) -> AccountInfo:
    info = AccountInfo(provider_id="google", name="Google Gemini", url=GEMINI_USAGE_URL)
    info.lines.append(
        AccountLine("Ключ API", "найден в OpenCode" if has_key else "не найден", "good" if has_key else "dim")
    )
    info.lines.append(AccountLine("Остаток", "по API-ключу не отдаётся", "dim"))
    info.lines.append(AccountLine("Где смотреть", "aistudio.google.com/usage", "dim"))
    return info
