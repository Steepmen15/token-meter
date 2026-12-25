# -*- coding: utf-8 -*-
"""Google Gemini: API keys do not expose remaining quota or usage.

We only report whether a key is configured and point the user to AI Studio,
where Google shows usage and rate limits. Token counts for Gemini calls made
through OpenCode still come from the local OpenCode database.
"""

from __future__ import annotations

from ..config import GEMINI_USAGE_URL
from ..i18n import t
from ..model import AccountInfo, AccountLine
from ..settings import Settings


def gemini_account(has_key: bool, settings: Settings | None = None) -> AccountInfo:
    lang = (settings or Settings()).normalized().language
    info = AccountInfo(provider_id="google", name="Google Gemini", url=GEMINI_USAGE_URL)
    info.lines.append(
        AccountLine(
            t(lang, "gem.api_key"),
            t(lang, "gem.found") if has_key else t(lang, "gem.not_found"),
            "good" if has_key else "dim",
        )
    )
    info.lines.append(AccountLine(t(lang, "gem.remaining"), t(lang, "gem.not_exposed"), "dim"))
    info.lines.append(AccountLine(t(lang, "gem.where"), "aistudio.google.com/usage", "dim"))
    return info
