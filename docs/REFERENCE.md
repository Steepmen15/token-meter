# Token Meter — подробности / reference

Дополнительные сведения: откуда берутся данные, все флаги командной строки, переменные окружения, ограничения и устройство проекта. Краткая инструкция — в [README](../README.md).

## Откуда берутся данные

| Провайдер | Токены | Баланс / лимит | Откуда берутся ключи |
|---|---|---|---|
| **rusAPI** | локальная база OpenCode | `GET {baseURL}/balance` — баланс, потрачено, начислено, статус | `opencode.json` → `provider.rusapi.options` или `RUSAPI_API_KEY`, `RUSAPI_BASE_URL` |
| **OpenCode Zen** | OpenCode Console API, `usage/cost-by-day` | `billing/status`, `billing/account` | вход в OpenCode (таблица `credential`) или `OPENCODE_ZEN_TOKEN`, `OPENCODE_ZEN_ORG_ID`, `OPENCODE_ZEN_SERVER` |
| **OpenRouter** | локальная база OpenCode | `GET /api/v1/key` и `/api/v1/credits` — расход по ключу, дневной/недельный/месячный, лимит, кредиты | вход в OpenCode или `OPENROUTER_API_KEY` |
| **Google Gemini** | локальная база OpenCode | по API-ключу не отдаётся — ссылка на AI Studio | вход в OpenCode или `GEMINI_API_KEY`, `GOOGLE_API_KEY` |
| **Любой другой провайдер** (Anthropic, OpenAI, DeepSeek, xAI, Groq, Mistral, …) | локальная база OpenCode | карточка баланса не создаётся: публичного API баланса по ключу у этих провайдеров нет | — |

База OpenCode (`opencode.db`, путь по умолчанию `~/.local/share/opencode/opencode.db`; переопределяется переменной `OPENCODE_DB` или флагом `--db`) читается **только на чтение**. Из сообщений assistant берутся `providerID`, `model`, `tokens` и `cost`, и группировка идёт по фактическим значениям из базы — заранее заданного списка провайдеров нет. Поддерживаются схема OpenCode 2.x (`session_message`) и старая схема 1.x (`message`).

Карточки балансов создаются и сетевые запросы выполняются **только для подключённых провайдеров**: если ключа или входа нет, карточки нет и запрос никуда не уходит.

Пути к данным OpenCode:

- конфиг: `~/.config/opencode/opencode.json` (или `OPENCODE_CONFIG_DIR`);
- данные: `~/.local/share/opencode/` (или `XDG_DATA_HOME`).

## Переменные окружения

Переменные окружения важнее данных OpenCode.

| Переменная | Назначение |
|---|---|
| `OPENROUTER_API_KEY` | ключ OpenRouter |
| `OPENCODE_ZEN_TOKEN`, `OPENCODE_ZEN_ORG_ID`, `OPENCODE_ZEN_SERVER` | доступ к OpenCode Console API |
| `RUSAPI_API_KEY`, `RUSAPI_BASE_URL` | ключ и адрес API rusAPI (по умолчанию `https://rusapix.ru/v1`) |
| `GEMINI_API_KEY` или `GOOGLE_API_KEY` | ключ Gemini (показывается только факт наличия ключа) |
| `OPENCODE_DB` | путь к `opencode.db` |
| `OPENCODE_CONFIG_DIR` | папка с `opencode.json` |
| `XDG_DATA_HOME` | базовая папка данных (как в OpenCode) |
| `NO_COLOR` | отключить цвета |

## Команды и флаги

```bash
python -m tokemeter                        # интерактивный дашборд в текущем окне
python -m tokemeter --once                 # напечатать один кадр и выйти
python -m tokemeter --period 30d --once    # конкретный период
python -m tokemeter --json                 # те же данные в JSON (для скриптов)
python -m tokemeter --no-network           # только локальная база, без запросов к API
python -m tokemeter --no-color             # без ANSI-цветов
python -m tokemeter --refresh 60           # автообновление раз в минуту
```

| Флаг | Описание |
|---|---|
| `--period today\|7d\|30d\|all` | период по умолчанию (по умолчанию `7d`) |
| `--once` | один кадр в stdout и выход (без интерактива) |
| `--json` | вывод в JSON; подразумевает `--once` |
| `--no-network` | не обращаться к API провайдеров |
| `--no-color` | отключить цвета (также уважается переменная `NO_COLOR`) |
| `--db PATH` | путь к `opencode.db` |
| `--timeout SEC` | таймаут запросов к API (по умолчанию 10) |
| `--ttl SEC` | сколько секунд кешировать ответы API (по умолчанию 30) |
| `--refresh SEC` | автообновление в интерактивном режиме (0 — выключено) |
| `--width N`, `--height N` | размер кадра для `--once` (0 — по размеру окна / без ограничения) |
| `--version` | версия |

Если stdout не терминал (перенаправление в файл, пайп, планировщик задач), инструмент сам работает в режиме `--once` без цветов.

## Управление

| Клавиша | Действие |
|---|---|
| `1` `2` `3` `4` | период: Сегодня / 7 дней / 30 дней / Всё время |
| `←` `→`, `Tab` | переключить период назад / вперёд |
| `R` (или `К` в русской раскладке) | обновить данные с API провайдеров |
| `Q`, `Esc` (или `Й`) | выход |

Ответы API кешируются на 30 секунд, поэтому переключение периода не дёргает провайдеров лишний раз; `R` обновляет принудительно.

Дашборд подстраивается под размер окна: в невысоком окне остаются итоги, провайдеры, балансы и подсказки по клавишам; при увеличении окна появляются разбивка по типам токенов, примечания и блок «Модели».

## Ограничения

- «Сколько токенов осталось» провайдеры обычно не показывают: остаток — это деньги на балансе или лимиты запросов. Поэтому «потрачено токенов» — точно, а «осталось» — где API отдаёт баланс или лимит.
- **OpenCode Zen** отдаёт только общее число токенов за день, без разбивки по моделям и типам. В строке «Разбивка» эти токены не участвуют — там только провайдеры, которые дают детализацию.
- **OpenRouter**: детальная активность (`/api/v1/activity`) доступна только management-ключам, поэтому обычный ключ показывает расход и лимит в деньгах, а токены берутся из вызовов через OpenCode.
- **Gemini**: остаток и лимиты видны только в [AI Studio](https://aistudio.google.com/usage).
- Для OpenCode Zen после полуночи по UTC дневные данные могут появляться с небольшой задержкой.
- Для OpenCode Zen нужен `User-Agent` вида `opencode/2.6.7` — Console API за Cloudflare отклоняет «питоновский» User-Agent (ошибка 1010).

## Приватность и безопасность

- Токены и ключи никогда не выводятся на экран, не пишутся в логи и не сохраняются инструментом; адрес аккаунта в карточке Zen маскируется (`gl***@gmail.com`).
- Ключи отправляются только их владельцу: rusAPI — на `{baseURL}/balance`, OpenCode Zen — на Console API, OpenRouter — на `api.openrouter.ai`. Больше никаких сетевых запросов нет; `--no-network` отключает и их.
- `opencode.db` и конфиг OpenCode только читаются; инструмент ничего не меняет в OpenCode.
- В репозиторий не попадают `opencode.json`, `opencode.db`, `.env` и ключи — см. `.gitignore`.

## Структура проекта

```text
token-meter/
├── TokenMeter.cmd           # запуск в отдельном окне на Windows
├── run.sh                   # запуск на Linux/macOS
├── docs/
│   ├── REFERENCE.md         # этот файл
│   └── screenshots/         # скриншоты для README
├── tokemeter/
│   ├── __main__.py          # python -m tokemeter
│   ├── cli.py               # разбор аргументов
│   ├── app.py               # состояние и интерактивный цикл
│   ├── dashboard.py         # сборка дашборда из источников
│   ├── config.py            # поиск базы, ключей и конфига OpenCode
│   ├── model.py             # структуры данных
│   ├── formatting.py        # форматирование чисел и денег
│   ├── sources/
│   │   ├── opencode_db.py   # токены из локальной базы OpenCode
│   │   ├── opencode_zen.py  # OpenCode Console API
│   │   ├── openrouter.py    # OpenRouter API
│   │   ├── rusapi.py        # rusAPI /balance
│   │   ├── gemini.py        # информация о Gemini
│   │   └── http.py          # минимальный HTTP-клиент
│   └── ui/
│       ├── render.py        # вёрстка кадра (без I/O, легко тестировать)
│       ├── terminal.py      # ANSI, альтернативный экран, ввод
│       └── theme.py         # цвета
├── tests/                   # unittest, без зависимостей
├── .github/workflows/tests.yml
├── pyproject.toml
└── LICENSE
```

## Разработка

```bash
python -m unittest discover -v
```

Зависимостей нет: тесты и приложение используют только стандартную библиотеку. Сборка пакета проверена через `pip wheel . --no-deps`.
