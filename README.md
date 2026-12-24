# Token Meter

A small terminal dashboard that shows **how many tokens** you have spent on AI providers and what is left on your balances — in a separate terminal window, without opening provider websites.

![Token Meter main screen](docs/screenshots/main.png)

## Why it exists

I use OpenCode and wanted one simple answer: **how many tokens did I spend, and how many are left?** Visiting provider websites every time just to check is annoying. The popular quota plugins show a bill in dollars, not tokens — and I wanted tokens. So I built this little meter for myself.

## What it shows

- Tokens for today, 7 days, 30 days or all time: totals, per provider and per model, with input / output / reasoning / cache.
- Balances and limits wherever the provider exposes them.
- Token counts come from your local OpenCode database, so **any provider you have used through OpenCode** shows up — there is no hard-coded list. Balance cards are created only for connected providers that have a public balance API.

| Provider | Tokens | Balance / limit |
|---|---|---|
| **OpenCode Zen** | Console API, by day | balance, limit, monthly spend |
| **OpenRouter** | OpenCode database | key spend (day / 7 / 30 days), limit, credits |
| **rusAPI** | OpenCode database | balance, spent, granted, status |
| **Google Gemini** | OpenCode database | API key does not expose the balance — link to AI Studio |

## Install

Needs only **Python 3.10+** — no dependencies, standard library only. If OpenCode is already set up, keys are picked up automatically; environment variables (`OPENROUTER_API_KEY`, `OPENCODE_ZEN_TOKEN`, `RUSAPI_API_KEY`, `GEMINI_API_KEY`, …) also work and take priority.

### Manually

**Windows** — clone or download the repo and double-click `TokenMeter.cmd`. It opens a separate 120×50 window, turns on UTF-8 and stays open if something goes wrong. (You can drag `TokenMeter.cmd` to the desktop to make a shortcut.)

**Linux / macOS**:

```bash
git clone https://github.com/Steepmen15/token-meter.git
cd token-meter
./run.sh
```

**Any system**, from the project folder:

```bash
python -m tokemeter
```

Optional: `pip install .`, then the `token-meter` command is available.

### Let an AI do it

Just send the repository link and this prompt to your AI agent (OpenCode, Cursor, Claude Code, …):

```text
Set up Token Meter from https://github.com/Steepmen15/token-meter for me:
1. Clone the repository into a convenient folder (for example ~/source/repos/token-meter).
2. Check that Python 3.10+ is available — nothing else needs to be installed.
3. On Windows, create a shortcut that runs TokenMeter.cmd; on Linux/macOS make run.sh executable.
4. Run `python -m tokemeter --once` and show me the result.
Do not change my OpenCode config or any existing files.
```

## Can my keys leak?

No. The repository contains **no keys**, no `opencode.json`, no `opencode.db` and no `.env` (`.gitignore` keeps them out). The tool reads keys locally at startup, never prints or logs them, and sends them only to the provider they belong to; the account e-mail in the Zen card is masked (`gl***@gmail.com`). `--no-network` turns off every network request. More in [docs/REFERENCE.md](docs/REFERENCE.md).

## Controls

| Key | Action |
|---|---|
| `1` `2` `3` `4` | Today / 7 days / 30 days / All time |
| `←` `→`, `Tab` | previous / next period |
| `R` | refresh from provider APIs |
| `Q`, `Esc` | quit |

`python -m tokemeter --once` prints one frame and exits, `--json` gives the same data as JSON, `--help` lists all flags. Details, limitations and project layout: [docs/REFERENCE.md](docs/REFERENCE.md).

---

## Ну а теперь для наших

Если коротко: **Token Meter показывает, сколько токенов ты потратил и сколько денег осталось на балансах, прямо в отдельном окне терминала.** Никаких сайтов провайдеров и догадок «сколько там уже ушло».

![Token Meter, период «30 дней»](docs/screenshots/30-days.png)

### Зачем я это сделал

Я пользуюсь OpenCode и хотел просто увидеть, **сколько токенов у меня ушло и сколько осталось**. Заходить ради этого на сайт или гадать по счётчикам не хотелось. Популярные плагины квот для OpenCode мне не подходили: они показывают счёт в долларах, а мне было интересно, сколько именно токенов потрачено и сколько ещё есть. Поэтому я и придумал такой инструмент — Token Meter.

### Что он умеет

- Считает токены за сегодня, 7 дней, 30 дней или за всё время: всего, по провайдерам и по моделям. Видно, сколько ушло на вход, выход, рассуждения и кэш.
- Показывает балансы и лимиты там, где провайдер их отдаёт: у **OpenCode Zen**, **OpenRouter**, **rusAPI** — деньги и лимиты, у **Google Gemini** — что ключ найден и где посмотреть расход.
- Работает с любыми провайдерами, которыми ты пользуешься через OpenCode: токены берутся из локальной базы OpenCode, заранее заданного списка нет. Если ты, например, сидишь на Anthropic или DeepSeek, они тоже появятся в таблице — просто без карточки баланса, потому что такие провайдеры баланс по ключу не отдают. Карточки с балансом появляются только у тех, кто реально подключён.

Честно про главное: **«сколько токенов осталось» тебе не покажет никто** — токены не лежат на счёте, как рубли. Поэтому Token Meter показывает, сколько токенов потрачено, а рядом — сколько осталось денег или лимита. У OpenCode Zen, кстати, только общее число токенов за день, без разбивки по моделям; у OpenRouter детальная статистика доступна лишь management-ключам. Всё это написано в [docs/REFERENCE.md](docs/REFERENCE.md) и подсказывается в самом дашборде.

### Как установить

Нужен только **Python 3.10 или новее** — больше ничего ставить не надо. Если OpenCode у тебя уже настроен, ключи подхватятся сами.

**Руками**

- **Windows:** скачай репозиторий и дважды кликни по `TokenMeter.cmd` — откроется отдельное окно 120×50. Можно перетащить `TokenMeter.cmd` на рабочий стол, чтобы был ярлык.
- **Linux / macOS:** `./run.sh` в папке проекта.
- **Или вручную:** `python -m tokemeter` из папки проекта. При желании `pip install .` — тогда появится команда `token-meter`.
- Если ключи не в OpenCode, их можно задать переменными окружения: `OPENROUTER_API_KEY`, `OPENCODE_ZEN_TOKEN`, `RUSAPI_API_KEY`, `GEMINI_API_KEY`.

**Просто отправь ссылку ИИ**

Если пользуешься ИИ-агентом (OpenCode, Cursor, Claude Code — любым), скопируй этот текст и отправь ему вместе со ссылкой на репозиторий:

```text
Установи мне Token Meter из https://github.com/Steepmen15/token-meter :
1. Склонируй репозиторий в удобную папку (например ~/source/repos/token-meter).
2. Проверь, что есть Python 3.10+ — больше ничего устанавливать не нужно.
3. Если Windows — создай ярлык, который запускает TokenMeter.cmd; если Linux/macOS — сделай run.sh исполняемым.
4. Запусти `python -m tokemeter --once` и покажи результат.
Мой конфиг OpenCode и другие существующие файлы не меняй.
```

### Управление

- `1` `2` `3` `4` — Сегодня / 7 дней / 30 дней / Всё время.
- `←` `→` или `Tab` — переключить период.
- `R` — обновить данные с сайтов провайдеров (на русской раскладке тоже работает — `К`).
- `Q` или `Esc` — выход.

Окно само подстраивается под высоту: в невысоком окне остаются итоги, провайдеры, балансы и подсказки, а при увеличении появляются разбивка по токенам и блок «Модели».

Для скриптов: `python -m tokemeter --once` — один кадр и выход, `--json` — те же данные в JSON, `--no-network` — вообще без сети, `--no-color` — без цветов. Полный список флагов — в [docs/REFERENCE.md](docs/REFERENCE.md).

### А ключи не утекут?

Нет. В репозитории нет ни одного ключа, нет `opencode.json`, базы OpenCode и `.env` — `.gitignore` не даёт им туда попасть. Token Meter читает ключи только у тебя на компьютере, нигде их не печатает и не пишет в логи, а отправляет только самим провайдерам (OpenCode Zen, OpenRouter, rusAPI). Флаг `--no-network` отключает сеть совсем. Почта в карточке аккаунта на скриншотах замаскирована.

## Лицензия

[MIT](LICENSE)
