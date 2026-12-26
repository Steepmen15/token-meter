# Token Meter

[![tests](https://github.com/Steepmen15/token-meter/actions/workflows/tests.yml/badge.svg?branch=main)](https://github.com/Steepmen15/token-meter/actions/workflows/tests.yml)
[![release](https://img.shields.io/github/v/release/Steepmen15/token-meter)](https://github.com/Steepmen15/token-meter/releases)
[![python](https://img.shields.io/badge/python-3.10%2B-blue)](pyproject.toml)
[![license](https://img.shields.io/badge/license-MIT-green)](LICENSE)
[![dependencies](https://img.shields.io/badge/dependencies-none-brightgreen)](pyproject.toml)

A small dashboard that shows **how many tokens** you have spent on AI providers and what is left on your balances — as a native window inside the Rune (OpenCode desktop) app, or as a terminal dashboard in a separate window, without opening provider websites. The screenshots below are from Rune.

![Token Meter main screen](docs/screenshots/main.png)

![Token Meter in Rune: Overview, scrolling, and the All providers tab](docs/screenshots/demo-en.gif)

## Why it exists

I use OpenCode and wanted one simple answer: **how many tokens did I spend, and how many are left?** Visiting provider websites every time just to check is annoying. The popular quota plugins show a bill in dollars, not tokens — and I wanted tokens. So I built this little meter for myself.

## What it shows

- Tokens for today, 7 days, 30 days or all time: totals, per provider and per model, with input / output / reasoning / cache.
- Balances and limits wherever the provider exposes them.
- **“All providers” tab in Rune:** only the providers you have connected, in one table, without extra labels — straight to how much is left (balance or unused limit in your currency, because providers report money rather than tokens) and, when the provider publishes a periodic budget or limit, how long until it resets.
- **Interface language** — Russian or English, **currency** — US dollars or Russian rubles (the CBR rate is fetched and cached automatically, all balances and costs are converted), and **what to show** — tokens and money together, tokens only or money only. All three are chosen in a small three-step wizard on the very first run and can be changed later without reinstalling (key `S` in the dashboard, the "Settings" button in Rune, or `--set`), the choices are saved to a config file.
- Token counts come from your local OpenCode database, so **any provider you have used through OpenCode** shows up - there is no hard-coded list. Balance cards are created only for connected providers that have a public balance API.

| Provider | Tokens | Balance / limit |
|---|---|---|
| **OpenCode Zen** | Console API, by day | balance, limit, monthly spend; spending budgets and their reset countdown (when the account has a budget) |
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

**First launch.** When there is no settings file yet, Token Meter asks three questions one by one: interface language (Русский / English), currency (USD / RUB) and what to show in the usage report (tokens and currency / tokens only / currency only). Pick with `1`–`3`, go back with `Backspace`. The result is saved to `%APPDATA%\token-meter\config.json` (or `~/.config/token-meter/config.json` on Linux/macOS), so it survives reinstalling, and can be changed at any time by pressing `S` in the dashboard. One-shot `--once` and `--json` runs never ask questions and just use the saved settings (defaults: Russian, USD, tokens + currency).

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

### Inside OpenCode (slash commands)

If you use OpenCode 2.x, you can open the same dashboard without leaving the chat:

- `/tokens` or `/tok` — English command
- `/токены` or `/ток` — Russian command

An optional word after the command picks the period, for example `/tokens 30d` or `/ток всё` (`today`, `7d`, `30d`, `all`; also `1`, `7`, `30`, `0`, `всё`, `все`).

The command **never becomes a chat message**: no model request is made, so no tokens are spent — it works even when the provider balance is zero. The plugin is a thin shell around the same Python code: it asks `python -m tokemeter --json` for the numbers and draws the window with OpenCode's own components. The plugin has two parts: the **GUI part** for the Rune desktop app (that is the one that puts commands into Rune's `/` menu; it draws a native window that follows the OpenCode theme) and the **TUI part** for `opencode` in a terminal (it shows the same dashboard as a text frame).

![Token Meter inside OpenCode](docs/screenshots/opencode.png)

**Rune (desktop app) — how to plug the GUI part in**

1. Keep the `opencode-plugin` folder where it is inside the `token-meter` folder you cloned (its `package.json` points Rune to `gui/plugin.toml`).
2. Open `~/.config/opencode/opencode.json` (on Windows: `C:\Users\<you>\.config\opencode\opencode.json`) and add a `"plugins"` array next to your existing keys (providers, MCP, …) — use forward slashes and your real paths:

   ```json
   {
     "plugins": [
       {
         "package": "C:/Users/<you>/source/repos/token-meter/opencode-plugin",
         "options": {
           "modulePath": "C:/Users/<you>/source/repos/token-meter",
           "python": "py -3"
         }
       }
     ]
   }
   ```

   If the file already has other entries, add this object to the existing `"plugins"` array. `python` is optional: on Windows `py -3`, `python` and `python3` are tried in that order.
3. Restart Rune completely (close its window, not just the tab). Rune will ask you to enable the plugin and will list the one permission it asks for: `process` — running the local Python process. Enable it (if you edit the plugin files later, Rune asks again because approval is tied to the file checksum; the **Reload** button is in Settings → Extensions → Plugins).
4. Type `/` — `/tokens`, `/tok`, `/токены` and `/ток` appear in the list (group "Token Meter", title **Token Meter: токены и балансы**). Run `/tokens`: on the very first run a three-step wizard opens right in the dialog — language, then currency, then what to show in the report; press "Next" and finally "Save", and the dashboard appears.

Inside the Rune window: the top row has two tabs — **Overview** and **All providers** — plus "Refresh" and "Settings". **Overview** has the period buttons and shows the report: at the top a summary card with the totals, then the provider table, notes, the models table and a grid of account balance cards. **All providers** shows a table of the providers you have connected: just the name, how much is left (balance or unused limit) and the "Resets in" countdown where the provider actually publishes a periodic budget or limit (otherwise a dash). Providers you have not connected are not listed. **Settings** opens the same three choices on one screen — save to apply, cancel to go back. Everything is drawn with native OpenCode components — cards, rounded pills, a native tab bar, table rows and typography — and the app's semantic theme colours, so it looks like the rest of Rune and changes with the theme (dark, light, or any custom one). `by Steepmen15` sits neatly in the bottom-right corner outside the scrolling area, so it never covers anything. The content scrolls if the window is small, numbers are selectable, and `Esc` or a click outside closes the dialog. The settings are stored in the same `config.json`, so the terminal dashboard and the TUI part use them too.

**Terminal `opencode` — how to plug the TUI part in**

1. Create or edit `~/.config/opencode/cli.json` (on Windows: `C:\Users\<you>\.config\opencode\cli.json`):

   ```json
   {
     "plugins": [
       {
         "package": "C:/Users/<you>/source/repos/token-meter/opencode-plugin",
         "options": {
           "modulePath": "C:/Users/<you>/source/repos/token-meter"
         }
       }
     ]
   }
   ```
2. Restart OpenCode and type `/tokens`. Inside the dialog: `1`–`4` — period, `R` (or `К`) — refresh, `Q` (or `Й`) / `Esc` — close.

Python 3.10+ must be installed; an unusual interpreter can be set with `"python": "/path/to/python"` in `options`. The plugin does not change your providers or MCP servers; to remove it, delete its entry from `opencode.json` (Rune) or `cli.json` (terminal). Details: [docs/REFERENCE.md](docs/REFERENCE.md).

## Can my keys leak?

No. The repository contains **no keys**, no `opencode.json`, no `opencode.db` and no `.env` (`.gitignore` keeps them out). The tool reads keys locally at startup, never prints or logs them, and sends them only to the provider they belong to; the account e-mail in the Zen card is masked (`gl***@gmail.com`). `--no-network` turns off every network request. More in [docs/REFERENCE.md](docs/REFERENCE.md).

## Controls

| Key | Action |
|---|---|
| `1` `2` `3` `4` | Today / 7 days / 30 days / All time |
| `←` `→`, `Tab` | previous / next period |
| `R` | refresh from provider APIs |
| `S` | settings: language, currency, what to show |
| `Q`, `Esc` | quit |

In the settings menu: `Up`/`Down` picks a row (language / currency / what to show), `Left`/`Right` changes the value, `Enter` or `S` saves, `Esc` cancels. On the Russian keyboard layout `К`, `Ы`, `Й` work instead of `R`, `S`, `Q`.

`python -m tokemeter --once` prints one frame and exits, `--json` gives the same data as JSON (the `view` block inside it is what the Rune window draws), `--setup` opens the settings wizard, `--set language=en currency=RUB display=both` saves the settings without questions, `--help` lists all flags. Details, limitations and project layout: [docs/REFERENCE.md](docs/REFERENCE.md).

If Token Meter saved you a trip to the provider dashboard, give it a star ⭐ — it helps other people find it.

---

## Ну а теперь для наших

Если коротко: **Token Meter показывает, сколько токенов ты потратил и сколько денег осталось на балансах, — нативным окном прямо в приложении Rune (OpenCode) или отдельным окном в терминале.** Никаких сайтов провайдеров и догадок «сколько там уже ушло». На скриншотах — окно в Rune.

![Token Meter, период «30 дней»](docs/screenshots/30-days.png)

### Зачем я это сделал

Я пользуюсь OpenCode и хотел просто увидеть, **сколько токенов у меня ушло и сколько осталось**. Заходить ради этого на сайт или гадать по счётчикам не хотелось. Популярные плагины квот для OpenCode мне не подходили: они показывают счёт в долларах, а мне было интересно, сколько именно токенов потрачено и сколько ещё есть. Поэтому я и придумал такой инструмент — Token Meter.

### Что он умеет

- Считает токены за сегодня, 7 дней, 30 дней или за всё время: всего, по провайдерам и по моделям. Видно, сколько ушло на вход, выход, рассуждения и кэш.
- Показывает балансы и лимиты там, где провайдер их отдаёт: у **OpenCode Zen**, **OpenRouter**, **rusAPI** — деньги и лимиты, у **Google Gemini** — что ключ найден и где посмотреть расход.
- **Вкладка «Все провайдеры» в Rune:** только подключённые провайдеры в одной таблице, без лишних пометок — сразу сколько осталось (баланс или неиспользованный лимит в выбранной валюте: провайдеры отдают деньги, а не число токенов) и, если у провайдера есть периодический бюджет или лимит, сколько времени до его сброса.
- Работает с любыми провайдерами, которыми ты пользуешься через OpenCode: токены берутся из локальной базы OpenCode, заранее заданного списка нет. Если ты, например, сидишь на Anthropic или DeepSeek, они тоже появятся в таблице — просто без карточки баланса, потому что такие провайдеры баланс по ключу не отдают. Карточки с балансом появляются только у тех, кто реально подключён.
- **Язык интерфейса** — русский или английский, **валюта** — доллары или рубли (курс ЦБ подтягивается и кешируется сам, все балансы и стоимость пересчитываются), и **что показывать** — токены вместе с валютой, только токены или только валюту. Всё это выбирается в мастере из трёх шагов при первом запуске и потом меняется без переустановки: клавишей `S` в дашборде, кнопкой «Настройки» в Rune или флагом `--set`. Выбор сохраняется в файл настроек.

Честно про главное: **«сколько токенов осталось» тебе не покажет никто** — токены не лежат на счёте, как рубли. Поэтому Token Meter показывает, сколько токенов потрачено, а рядом — сколько осталось денег или лимита. У OpenCode Zen, кстати, только общее число токенов за день, без разбивки по моделям; у OpenRouter детальная статистика доступна лишь management-ключам. Всё это написано в [docs/REFERENCE.md](docs/REFERENCE.md) и подсказывается в самом дашборде.

### Как установить

Нужен только **Python 3.10 или новее** — больше ничего ставить не надо. Если OpenCode у тебя уже настроен, ключи подхватятся сами.

**Руками**

- **Windows:** скачай репозиторий и дважды кликни по `TokenMeter.cmd` — откроется отдельное окно 120×50. Можно перетащить `TokenMeter.cmd` на рабочий стол, чтобы был ярлык.
- **Linux / macOS:** `./run.sh` в папке проекта.
- **Или вручную:** `python -m tokemeter` из папки проекта. При желании `pip install .` — тогда появится команда `token-meter`.
- Если ключи не в OpenCode, их можно задать переменными окружения: `OPENROUTER_API_KEY`, `OPENCODE_ZEN_TOKEN`, `RUSAPI_API_KEY`, `GEMINI_API_KEY`.

**Первый запуск.** Если файла настроек ещё нет, Token Meter по очереди задаст три вопроса: язык интерфейса (Русский / English), валюта (доллары / рубли) и что показывать в расходе за период (токены и валюта / только токены / только валюта). Выбор — цифрами `1`–`3`, назад — `Backspace`. Ответы сохраняются в `%APPDATA%\token-meter\config.json` (на Linux/macOS — `~/.config/token-meter/config.json`), поэтому переживают переустановку, а поменять их можно в любой момент клавишей `S` в дашборде. Режимы `--once` и `--json` вопросы не задают, а просто используют сохранённые настройки (по умолчанию: русский, доллары, токены и валюта).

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

### Прямо внутри OpenCode — команды через `/`

Если ты пользуешься OpenCode 2.x, Token Meter можно открыть, не выходя из чата. Достаточно написать в строке ввода:

- `/tokens` или `/tok` — короткая команда на английском;
- `/токены` или `/ток` — то же самое на русском.

После команды можно указать период: `/tokens 30d` или `/ток всё` (подойдут `today`, `7d`, `30d`, `all`, а также `1`, `7`, `30`, `0`, `всё`, `все`). Без уточнения открывается период «7 дней».

**Главное: команда выполняется прямо в интерфейсе OpenCode и не уходит в чат как сообщение.** Модель ничего не получает и не отвечает — значит, **токены не тратятся**, а окно открывается даже при нулевом балансе. Числа берутся из того же Python-кода, что и в терминале, с выбранными языком, валютой и режимом отображения. У плагина две части: **GUI-часть для приложения Rune** (именно она добавляет команды в меню `/` в Rune и рисует нативное окно, которое подстраивается под тему OpenCode) и **TUI-часть для `opencode` в терминале** (показывает тот же дашборд текстовым кадром).

![Token Meter внутри OpenCode](docs/screenshots/opencode.png)

![Демонстрация Token Meter в Rune: обзор, прокрутка и вкладка «Все провайдеры»](docs/screenshots/demo-ru.gif)

**Rune (приложение) — как подключить GUI-часть**

1. Папку `opencode-plugin` оставь на месте, внутри склонированной папки `token-meter` (её `package.json` указывает Rune на `gui/plugin.toml`).
2. Открой `~/.config/opencode/opencode.json` (на Windows это `C:\Users\<ты>\.config\opencode\opencode.json`) и добавь рядом с уже существующими ключами (провайдеры, MCP, …) массив `"plugins"`. Пути пиши через прямой слеш `/` и подставь свои:

   ```json
   {
     "plugins": [
       {
         "package": "C:/Users/<ты>/source/repos/token-meter/opencode-plugin",
         "options": {
           "modulePath": "C:/Users/<ты>/source/repos/token-meter",
           "python": "py -3"
         }
       }
     ]
   }
   ```

   Если в файле уже есть другие плагины — просто добавь этот объект в существующий список `"plugins"`. Поле `python` необязательное: на Windows сами перебираются `py -3`, `python` и `python3`.
3. Полностью перезапусти Rune (закрой окно приложения целиком, а не только вкладку). Rune попросит включить плагин и покажет одно разрешение, которое он просит: `process` — запуск локального процесса Python. Включи его (если потом поменяешь файлы плагина, Rune спросит заново — подтверждение привязано к контрольной сумме файлов; кнопка **Reload** есть в «Настройки → Расширения → Плагины»).
4. Напечатай `/` — в списке появятся `/tokens`, `/tok`, `/токены` и `/ток` (группа «Token Meter», название **Token Meter: токены и балансы**). Выполни `/tokens`: при самом первом запуске прямо в окне откроется мастер из трёх шагов — язык, затем валюта, затем что показывать в расходе. Нажимаешь «Далее», на последнем шаге — «Сохранить», и появляется дашборд.

В окне Rune сверху две вкладки — **«Обзор»** и **«Все провайдеры»** — а также кнопки «Обновить» и «Настройки». На вкладке **«Обзор»** есть кнопки периодов и сам отчёт: сверху карточка-сводка с итогами, ниже таблица провайдеров, примечания, таблица моделей и сетка карточек с балансами аккаунтов. Вкладка **«Все провайдеры»** показывает таблицу только подключённых провайдеров: название, сколько осталось (баланс или остаток лимита) и обратный отсчёт в столбце «До сброса» там, где у провайдера действительно есть периодический бюджет или лимит (иначе — прочерк). Неподключённые провайдеры в список не попадают. **«Настройки»** открывают те же три выбора на одном экране: «Сохранить» применяет и перерисовывает дашборд, «Отмена» возвращает назад. Всё нарисовано нативными компонентами OpenCode — карточками, скруглёнными кнопками-«пилюлями», нативной панелью вкладок и табличными строками — и семантическими цветами темы, поэтому окно выглядит как часть Rune и само меняется вместе с темой (тёмной, светлой или любой своей). Аккуратная подпись `by Steepmen15` стоит в правом нижнем углу отдельной строкой вне прокручиваемой области и ничего не перекрывает. Если окно маленькое — содержимое прокручивается, числа можно выделить, `Esc` или клик вне окна закрывают диалог. Настройки лежат в том же `config.json`, поэтому их видят и терминальный дашборд, и TUI-часть.

**Терминальный `opencode` — как подключить TUI-часть**

1. Создай или открой файл `~/.config/opencode/cli.json` (на Windows это `C:\Users\<ты>\.config\opencode\cli.json`):

   ```json
   {
     "plugins": [
       {
         "package": "C:/Users/<ты>/source/repos/token-meter/opencode-plugin",
         "options": {
           "modulePath": "C:/Users/<ты>/source/repos/token-meter"
         }
       }
     ]
   }
   ```
2. Перезапусти OpenCode и напечатай `/tokens`. Внутри окна: `1`–`4` — период, `R` или `К` — обновить, `Q` или `Й`, а также `Esc` — закрыть.

Нужен только Python 3.10+; другой интерпретатор можно указать в `options` полем `"python": "/путь/к/python"`. Плагин не трогает провайдеров и MCP, а чтобы его убрать, удали его запись из `opencode.json` (Rune) или `cli.json` (терминал). Подробности — в [docs/REFERENCE.md](docs/REFERENCE.md).

### Управление

- `1` `2` `3` `4` — Сегодня / 7 дней / 30 дней / Всё время.
- `←` `→` или `Tab` — переключить период.
- `R` — обновить данные с сайтов провайдеров (на русской раскладке тоже работает — `К`).
- `S` — настройки: язык, валюта, что показывать (на русской раскладке — `Ы`).
- `Q` или `Esc` — выход.

В меню настроек: `↑/↓` — строка (язык / валюта / что показывать), `←/→` — значение, `Enter` или `S` — сохранить, `Esc` — отмена. В мастере первого запуска: `1`–`3` — выбрать, `Backspace` — назад.

Окно само подстраивается под высоту: в невысоком окне остаются итоги, провайдеры, балансы и подсказки, а при увеличении появляются разбивка по токенам и блок «Модели».

Для скриптов: `python -m tokemeter --once` — один кадр и выход, `--json` — те же данные в JSON (блок `view` в нём — то, что рисует окно Rune), `--no-network` — вообще без сети, `--no-color` — без цветов, `--setup` — мастер настроек, `--set language=en currency=RUB display=both` — сохранить настройки без вопросов, `--show-settings` — показать их в JSON. Полный список флагов — в [docs/REFERENCE.md](docs/REFERENCE.md).

### А ключи не утекут?

Нет. В репозитории нет ни одного ключа, нет `opencode.json`, базы OpenCode и `.env` — `.gitignore` не даёт им туда попасть. Token Meter читает ключи только у тебя на компьютере, нигде их не печатает и не пишет в логи, а отправляет только самим провайдерам (OpenCode Zen, OpenRouter, rusAPI). Флаг `--no-network` отключает сеть совсем. Почта в карточке аккаунта на скриншотах замаскирована.

Если Token Meter пригодился — поставь звёздочку ⭐: по звёздам проект находят другие.

## Лицензия

[MIT](LICENSE)
