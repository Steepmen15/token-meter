# -*- coding: utf-8 -*-
"""Interface strings in Russian and English (stdlib only, no gettext needed)."""

from __future__ import annotations

STRINGS: dict[str, dict[str, str]] = {
    "ru": {
        # header / periods
        "tagline": "расход токенов и балансы AI-провайдеров",
        "updated": "обновлено {time}",
        "period.today": "Сегодня",
        "period.7d": "7 дней",
        "period.30d": "30 дней",
        "period.all": "Всё время",
        # tokens section
        "section.tokens": "ТОКЕНЫ ЗА ПЕРИОД · {period}",
        "section.cost": "СТОИМОСТЬ ЗА ПЕРИОД · {period}",
        "empty.tokens": "  За выбранный период токенов пока нет.",
        "total": "  Итого  ",
        "breakdown": "  Разбивка  ",
        "tokens.word": "токенов",
        "type.input": "вход",
        "type.output": "выход",
        "type.reasoning": "рассуждения",
        "type.cache_read": "кэш: чтение",
        "type.cache_write": "запись",
        "without.names": "(без {names})",
        "col.provider": "ПРОВАЙДЕР",
        "col.tokens": "ТОКЕНЫ",
        "col.requests": "ЗАПРОСОВ",
        "col.input": "ВХОД",
        "col.output": "ВЫХОД",
        "col.cache_read": "КЭШ ЧТ.",
        "col.cache_write": "КЭШ ЗАП.",
        "col.cost": "СТОИМОСТЬ",
        "col.model": "МОДЕЛЬ",
        "note.no_breakdown": "{name}: только общее число токенов — без разбивки по моделям и типам.",
        "no.models": "  По моделям данных нет.",
        "no.room.models": "  Не хватает высоты окна — увеличьте окно, чтобы увидеть модели.",
        "more.models": "  … ещё {n} {word} — увеличьте окно",
        # accounts
        "section.providers": "ПРОВАЙДЕРЫ",
        "section.accounts": "АККАУНТЫ И БАЛАНСЫ",
        "accounts.none": "  Аккаунты не настроены.",
        "error": "Ошибка",
        "unknown.error": "неизвестная ошибка",
        "status": "Статус",
        "no.data": "нет данных",
        "error.prefix": "ошибка: {err}",
        "unknown": "неизвестно",
        "section.models": "МОДЕЛИ",
        "footer.full": "  1–4 — период  ·  ←/→ — переключение  ·  R — обновить  ·  S — настройки  ·  Q — выход",
        "footer.short": "  1–4 период · ←/→ · R обновить · S настройки · Q выход",
        # loading / errors
        "loading.title": "Загрузка данных…",
        "loading.text": "Читаю базу OpenCode и опрашиваю провайдеров",
        "error.title": "Не удалось построить дашборд",
        "hint.retry": "R — повторить  ·  Q — выход",
        # wizard
        "wizard.title": "Token Meter — первая настройка",
        "wizard.step": "Шаг {n} из {total}",
        "wizard.language.question": "Выберите язык интерфейса / Choose interface language:",
        "wizard.currency.question": "В какой валюте показывать суммы?",
        "wizard.currency.note": "Курс ЦБ подтягивается автоматически, балансы провайдеров пересчитываются в выбранную валюту.",
        "wizard.display.question": "Что показывать в расходе за период?",
        "wizard.display.note": "Балансы аккаунтов всегда показываются в выбранной валюте. Изменить всё это можно потом в дашборде клавишей S.",
        "wizard.nav": "1–3 — выбрать  ·  Backspace — назад",
        "opt.lang.ru": "Русский",
        "opt.lang.en": "English",
        "opt.currency.USD": "Доллары (USD)",
        "opt.currency.RUB": "Рубли (RUB)",
        "opt.display.both": "Токены и валюта",
        "opt.display.tokens": "Только токены",
        "opt.display.money": "Только валюта",
        "setup.saved": "Настройки сохранены: {path}",
        "setup.need_tty": "Для --setup нужен настоящий терминал: запустите команду в окне терминала вручную.",
        # settings menu
        "menu.title": "НАСТРОЙКИ",
        "menu.language": "Язык интерфейса",
        "menu.currency": "Валюта",
        "menu.display": "Что показывать в расходе",
        "value.language.ru": "Русский",
        "value.language.en": "English",
        "value.currency.USD": "Доллары (USD)",
        "value.currency.RUB": "Рубли (RUB)",
        "value.display.both": "Токены и валюта",
        "value.display.tokens": "Только токены",
        "value.display.money": "Только валюта",
        "menu.nav": "↑/↓ — строка  ·  ←/→ — изменить  ·  Enter/S — сохранить  ·  Esc — отмена",
        "menu.note": "Стрелки меняют выбранный пункт. Настройки сохраняются в файл и остаются после перезапуска.",
        "menu.saved": "Настройки сохранены",
        # dashboard data
        "note.openrouter": "токены — только вызовы через OpenCode; активность OpenRouter доступна management-ключу",
        "offline.account.name": "Онлайн-источники",
        "offline.status": "Статус",
        "offline.disabled": "отключены флагом --no-network",
        "rate.note": "Курс: 1 $ = {rate} ₽ (ЦБ РФ)",
        # warnings from the database
        "warn.db_missing": "База OpenCode не найдена: {path}",
        "warn.db_open": "Не удалось открыть базу OpenCode: {error}",
        "warn.db_no_table": "В базе OpenCode не найдена таблица сообщений (неподдерживаемая версия).",
        "warn.db_read": "Ошибка чтения базы OpenCode: {error}",
        # account cards
        "acc.balance": "Баланс",
        "acc.spent": "Потрачено",
        "acc.granted": "Начислено",
        "acc.status": "Статус",
        "acc.limit": "Лимит",
        "acc.mode": "Режим",
        "acc.account": "Аккаунт",
        "acc.not_set": "не задан",
        "acc.available": "доступно",
        "acc.left": "осталось",
        "rus.err_nokey": "ключ или адрес API не найден (RUSAPI_API_KEY / provider.rusapi)",
        "rus.err_bad": "неожиданный ответ rusAPI",
        "or.err_nokey": "ключ не найден (OPENROUTER_API_KEY или вход в OpenCode)",
        "or.err_bad": "неожиданный ответ OpenRouter",
        "or.key_spend": "Расход по ключу",
        "or.periods": "День / 7 дн. / 30 дн.",
        "or.key_limit": "Лимит ключа",
        "or.credits": "Кредиты аккаунта",
        "or.plan": "Тариф",
        "or.free": "Free",
        "or.paid": "платный",
        "zen.err_nokey": "вход в OpenCode Zen не найден (нужен вход через OpenCode)",
        "zen.err_expired": "сессия OpenCode Console истекла — откройте OpenCode, чтобы обновить вход",
        "zen.err_bad": "неожиданный ответ OpenCode Console",
        "zen.this_month": "За этот месяц",
        "zen.stats": "Статистика токенов",
        "zen.unavailable": "недоступна: {error}",
        "gem.api_key": "Ключ API",
        "gem.found": "найден в OpenCode",
        "gem.not_found": "не найден",
        "gem.remaining": "Остаток",
        "gem.not_exposed": "по API-ключу не отдаётся",
        "gem.where": "Где смотреть",
        "http.no_connection": "нет соединения ({reason})",
        "http.timeout": "таймаут запроса",
    },
    "en": {
        "tagline": "AI token usage and provider balances",
        "updated": "updated {time}",
        "period.today": "Today",
        "period.7d": "7 days",
        "period.30d": "30 days",
        "period.all": "All time",
        "section.tokens": "TOKENS FOR THE PERIOD · {period}",
        "section.cost": "COST FOR THE PERIOD · {period}",
        "empty.tokens": "  No tokens for the selected period yet.",
        "total": "  Total  ",
        "breakdown": "  Breakdown  ",
        "tokens.word": "tokens",
        "type.input": "input",
        "type.output": "output",
        "type.reasoning": "reasoning",
        "type.cache_read": "cache: read",
        "type.cache_write": "write",
        "without.names": "(without {names})",
        "col.provider": "PROVIDER",
        "col.tokens": "TOKENS",
        "col.requests": "REQUESTS",
        "col.input": "INPUT",
        "col.output": "OUTPUT",
        "col.cache_read": "CACHE RD",
        "col.cache_write": "CACHE WR",
        "col.cost": "COST",
        "col.model": "MODEL",
        "note.no_breakdown": "{name}: total tokens only — no breakdown by model or token type.",
        "no.models": "  No per-model data.",
        "no.room.models": "  Not enough window height — enlarge the window to see models.",
        "more.models": "  … {n} more {word} — enlarge the window",
        "section.providers": "PROVIDERS",
        "section.accounts": "ACCOUNTS AND BALANCES",
        "accounts.none": "  No accounts configured.",
        "error": "Error",
        "unknown.error": "unknown error",
        "status": "Status",
        "no.data": "no data",
        "error.prefix": "error: {err}",
        "unknown": "unknown",
        "section.models": "MODELS",
        "footer.full": "  1–4 — period  ·  ←/→ — switch  ·  R — refresh  ·  S — settings  ·  Q — quit",
        "footer.short": "  1–4 period · ←/→ · R refresh · S settings · Q quit",
        "loading.title": "Loading data…",
        "loading.text": "Reading the OpenCode database and querying providers",
        "error.title": "Could not build the dashboard",
        "hint.retry": "R — retry  ·  Q — quit",
        "wizard.title": "Token Meter — first-run setup",
        "wizard.step": "Step {n} of {total}",
        "wizard.language.question": "Choose interface language / Выберите язык интерфейса:",
        "wizard.currency.question": "Which currency should amounts be shown in?",
        "wizard.currency.note": "The official CBR exchange rate is fetched automatically and provider balances are converted into the chosen currency.",
        "wizard.display.question": "What should the usage report show for the period?",
        "wizard.display.note": "Account balances are always shown in the chosen currency. You can change all of this later in the dashboard with the S key.",
        "wizard.nav": "1–3 — choose  ·  Backspace — back",
        "opt.lang.ru": "Русский",
        "opt.lang.en": "English",
        "opt.currency.USD": "US dollars (USD)",
        "opt.currency.RUB": "Russian rubles (RUB)",
        "opt.display.both": "Tokens and currency",
        "opt.display.tokens": "Tokens only",
        "opt.display.money": "Currency only",
        "setup.saved": "Settings saved: {path}",
        "setup.need_tty": "--setup needs a real terminal: run the command manually in a terminal window.",
        "menu.title": "SETTINGS",
        "menu.language": "Interface language",
        "menu.currency": "Currency",
        "menu.display": "Usage report columns",
        "value.language.ru": "Русский",
        "value.language.en": "English",
        "value.currency.USD": "US dollars (USD)",
        "value.currency.RUB": "Russian rubles (RUB)",
        "value.display.both": "Tokens and currency",
        "value.display.tokens": "Tokens only",
        "value.display.money": "Currency only",
        "menu.nav": "↑/↓ — row  ·  ←/→ — change  ·  Enter/S — save  ·  Esc — cancel",
        "menu.note": "Arrows change the selected item. Settings are saved to a file and survive restarts and reinstalls.",
        "menu.saved": "Settings saved",
        "note.openrouter": "tokens — OpenCode calls only; OpenRouter activity requires a management key",
        "offline.account.name": "Online sources",
        "offline.status": "Status",
        "offline.disabled": "disabled by --no-network",
        "rate.note": "Rate: 1 $ = {rate} ₽ (CBR)",
        "warn.db_missing": "OpenCode database not found: {path}",
        "warn.db_open": "Could not open the OpenCode database: {error}",
        "warn.db_no_table": "The OpenCode database has no message table (unsupported version).",
        "warn.db_read": "Error reading the OpenCode database: {error}",
        "acc.balance": "Balance",
        "acc.spent": "Spent",
        "acc.granted": "Granted",
        "acc.status": "Status",
        "acc.limit": "Limit",
        "acc.mode": "Mode",
        "acc.account": "Account",
        "acc.not_set": "not set",
        "acc.available": "available",
        "acc.left": "left",
        "rus.err_nokey": "API key or base URL not found (RUSAPI_API_KEY / provider.rusapi)",
        "rus.err_bad": "unexpected rusAPI response",
        "or.err_nokey": "API key not found (OPENROUTER_API_KEY or OpenCode sign-in)",
        "or.err_bad": "unexpected OpenRouter response",
        "or.key_spend": "Key spend",
        "or.periods": "Day / 7 d / 30 d",
        "or.key_limit": "Key limit",
        "or.credits": "Account credits",
        "or.plan": "Plan",
        "or.free": "Free",
        "or.paid": "paid",
        "zen.err_nokey": "OpenCode Zen sign-in not found (sign in through OpenCode)",
        "zen.err_expired": "OpenCode Console session expired — open OpenCode to refresh the sign-in",
        "zen.err_bad": "unexpected OpenCode Console response",
        "zen.this_month": "This month",
        "zen.stats": "Token stats",
        "zen.unavailable": "unavailable: {error}",
        "gem.api_key": "API key",
        "gem.found": "found in OpenCode",
        "gem.not_found": "not found",
        "gem.remaining": "Remaining",
        "gem.not_exposed": "not exposed by an API key",
        "gem.where": "Where to check",
        "http.no_connection": "no connection ({reason})",
        "http.timeout": "request timed out",
    },
}

PLURALS: dict[str, dict[str, tuple[str, ...]]] = {
    "ru": {
        "requests": ("запрос", "запроса", "запросов"),
        "models": ("модель", "модели", "моделей"),
        "tokens": ("токен", "токена", "токенов"),
    },
    "en": {
        "requests": ("request", "requests"),
        "models": ("model", "models"),
        "tokens": ("token", "tokens"),
    },
}


def norm_lang(language: str | None) -> str:
    return "en" if str(language or "").lower().startswith("en") else "ru"


def t(language: str | None, key: str, **kwargs: object) -> str:
    """Translate ``key`` into ``language``; falls back to Russian, then the key."""
    lang = norm_lang(language)
    template = STRINGS.get(lang, {}).get(key) or STRINGS["ru"].get(key) or key
    if kwargs:
        try:
            return template.format(**kwargs)
        except (KeyError, IndexError, ValueError):
            return template
    return template


def plural(language: str | None, n: int, word: str) -> str:
    """Pick the correct plural form of ``word`` (requests/models/tokens)."""
    lang = norm_lang(language)
    forms = PLURALS[lang][word]
    count = abs(int(n))
    if len(forms) == 2:
        return forms[0] if count == 1 else forms[1]
    if count % 10 == 1 and count % 100 != 11:
        return forms[0]
    if 2 <= count % 10 <= 4 and not 12 <= count % 100 <= 14:
        return forms[1]
    return forms[2]


def periods(language: str | None) -> list[tuple[str, str]]:
    """[(period_id, localized label), ...] in tab order."""
    lang = norm_lang(language)
    return [(key, t(lang, "period." + key)) for key in ("today", "7d", "30d", "all")]


def period_label(period: str, language: str | None) -> str:
    return dict(periods(language)).get(period, period)
