/**
 * Token Meter - GUI plugin for OpenCode Desktop (Rune).
 *
 * Adds the slash commands /tokens, /tok, /токены and /ток (plus the palette
 * entries). Each command opens a dialog that shows the Token Meter dashboard
 * rendered by `python -m tokemeter --once`. Nothing is sent to the model, so
 * no tokens are spent and the command works even with a zero balance.
 *
 * On the very first run (no config.json yet) the dialog shows a three-step
 * setup: interface language -> currency -> what to show in the usage report.
 * Later the same choices are available from the "Settings" button.
 *
 * The Python half stores the settings in %APPDATA%\token-meter\config.json,
 * so they survive restarts, reinstallations and moving the plugin folder.
 */
"use strict"

const plugin = require("@opencode/plugin")
const ui = require("@opencode/ui")

const DIALOG_ID = "token-meter"
// Characters per line and lines per frame requested from Python. At 11pt
// monospace this fits the x-large dialog (880 x 680 points) without wrapping.
const FRAME_WIDTH = 104
const FRAME_HEIGHT = 40
const ANSI = /\x1b\[[0-9;?]*[ -/]*[@-~]/g

const PERIODS = ["today", "7d", "30d", "all"]
const PERIOD_ALIASES = {
  today: "today",
  day: "today",
  "1": "today",
  "7d": "7d",
  "7": "7d",
  week: "7d",
  "30d": "30d",
  "30": "30d",
  month: "30d",
  all: "all",
  "0": "all",
  всё: "all",
  все: "all",
  весь: "all",
}

const LANGUAGE_OPTIONS = [
  ["ru", "Русский"],
  ["en", "English"],
]

const TEXT = {
  ru: {
    periods: { today: "Сегодня", "7d": "7 дней", "30d": "30 дней", all: "Всё время" },
    refresh: "Обновить",
    settings: "Настройки",
    retry: "Повторить",
    back: "Назад",
    next: "Далее",
    save: "Сохранить",
    cancel: "Отмена",
    loading: "Считаю токены и опрашиваю провайдеров…",
    errorTitle: "Не удалось построить дашборд",
    setupTitle: "Token Meter — первая настройка",
    settingsTitle: "Token Meter — настройки",
    step: "Шаг {n} из {total}",
    language: "Язык интерфейса",
    currency: "Валюта",
    display: "Что показывать в расходе за период",
    qLanguage: "Выберите язык интерфейса",
    qLanguageNote: "На этом языке будут подписи в окне Token Meter. Потом язык можно сменить в настройках.",
    qCurrency: "В какой валюте показывать суммы?",
    qCurrencyNote: "Курс ЦБ подтягивается автоматически, балансы провайдеров пересчитываются в выбранную валюту.",
    qDisplay: "Что показывать в расходе за период?",
    qDisplayNote: "Балансы аккаунтов всегда показываются в выбранной валюте. Изменить всё это можно потом кнопкой «Настройки».",
    optUsd: "Доллары (USD)",
    optRub: "Рубли (RUB)",
    optBoth: "Токены и валюта",
    optTokens: "Только токены",
    optMoney: "Только валюта",
    note: "Настройки сохраняются в файл (%APPDATA%\\token-meter\\config.json) и остаются после перезапуска и переустановки.",
    saveError: "Не удалось сохранить настройки:",
  },
  en: {
    periods: { today: "Today", "7d": "7 days", "30d": "30 days", all: "All time" },
    refresh: "Refresh",
    settings: "Settings",
    retry: "Retry",
    back: "Back",
    next: "Next",
    save: "Save",
    cancel: "Cancel",
    loading: "Counting tokens and querying providers…",
    errorTitle: "Could not build the dashboard",
    setupTitle: "Token Meter — first-run setup",
    settingsTitle: "Token Meter — settings",
    step: "Step {n} of {total}",
    language: "Interface language",
    currency: "Currency",
    display: "What to show in the usage report",
    qLanguage: "Choose interface language / Выберите язык интерфейса",
    qLanguageNote: "Token Meter will use this language for its labels. You can change it later in the settings.",
    qCurrency: "Which currency should amounts be shown in?",
    qCurrencyNote: "The official CBR exchange rate is fetched automatically and provider balances are converted into the chosen currency.",
    qDisplay: "What should the usage report show for the period?",
    qDisplayNote: "Account balances are always shown in the chosen currency. You can change all of this later with the Settings button.",
    optUsd: "US dollars (USD)",
    optRub: "Russian rubles (RUB)",
    optBoth: "Tokens and currency",
    optTokens: "Tokens only",
    optMoney: "Currency only",
    note: "Settings are saved to a file (%APPDATA%\\token-meter\\config.json) and survive restarts and reinstalls.",
    saveError: "Could not save the settings:",
  },
}

function dictionary(language) {
  return language === "en" ? TEXT.en : TEXT.ru
}

/** Normalise a command argument such as "30d", "7", "all", "всё". */
function parsePeriod(input) {
  if (input === undefined || input === null) return null
  const key = String(input).trim().toLowerCase().split(/\s+/)[0] || ""
  return PERIOD_ALIASES[key] || null
}

function stripAnsi(text) {
  return String(text || "").replace(ANSI, "")
}

function cleanOutput(text) {
  return stripAnsi(text).replace(/\r\n/g, "\n").replace(/\r/g, "\n").replace(/\n+$/, "")
}

function detectWindows() {
  try {
    if (typeof process !== "undefined" && process.platform) return process.platform === "win32"
    if (typeof navigator !== "undefined" && navigator.platform) return /win/i.test(String(navigator.platform))
  } catch (_) {
    // ignore and fall through
  }
  return false
}

module.exports = plugin.defineWindow((ctx) => {
  const dialog = ctx.GetService("Dialog")
  const processes = ctx.GetService("Process")
  const changed = ctx.CreateSignal()

  const options = ctx.options || {}
  const fallbackHome =
    typeof __dirname === "string" ? __dirname.replace(/[\\/]gui$/, "") : "."
  const modulePath = String(options.modulePath || options.home || fallbackHome)

  // ---- state (the dialog reads it; every change calls fire()) -------------
  let screen = "idle" // idle | loading | dashboard | error | setup | saving
  let period = "7d"
  let frameLines = []
  let errorText = ""
  let setupMode = true // true: step-by-step first-run wizard, false: settings form
  let step = 0
  let setupError = ""
  let settings = { language: "ru", currency: "USD", display: "both" }
  let draft = { language: "ru", currency: "USD", display: "both" }
  let attempt = 0

  function fire() {
    changed.Fire()
  }

  // ---- running the Python half ---------------------------------------------
  function pythonCandidates() {
    const explicit = options.python
    if (explicit) {
      const parts = String(explicit).split(/\s+/).filter(Boolean)
      if (parts.length) return [parts]
    }
    const windows = detectWindows()
    return windows
      ? [["py", "-3"], ["python"], ["python3"]]
      : [["python3"], ["python"]]
  }

  async function runPython(args, timeout) {
    const baseArgs = ["-m", "tokemeter", ...args]
    let last = null
    for (const candidate of pythonCandidates()) {
      const spec = {
        program: candidate[0],
        args: [...candidate.slice(1), ...baseArgs],
        cwd: modulePath,
        timeout: timeout || 30,
        env: { PYTHONUTF8: "1", PYTHONIOENCODING: "utf-8" },
      }
      let res
      try {
        res = await processes.RunAsync(spec)
      } catch (err) {
        res = {
          ok: false,
          error: String(err && err.message ? err.message : err),
          stdout: "",
          stderr: "",
        }
      }
      last = res
      // The interpreter could not even start (for example `py` on Linux):
      // try the next candidate. A started process with a non-zero code is
      // returned as is.
      const notStarted = !res || (res.error !== undefined && res.error !== null && res.error !== "")
      if (!notStarted) return res
    }
    return last || { ok: false, error: "Python interpreter not found", stdout: "", stderr: "" }
  }

  async function readSettings() {
    const res = await runPython(["--show-settings"], 20)
    if (res && res.ok) {
      try {
        const data = JSON.parse(String(res.stdout || "").trim())
        if (data && typeof data === "object") {
          return {
            language: data.language === "en" ? "en" : "ru",
            currency: data.currency === "RUB" ? "RUB" : "USD",
            display: ["both", "tokens", "money"].includes(data.display) ? data.display : "both",
            complete: Boolean(data.complete),
          }
        }
      } catch (_) {
        // fall through to the defaults
      }
    }
    return { language: "ru", currency: "USD", display: "both", complete: false }
  }

  async function fetchFrame() {
    const res = await runPython(
      [
        "--once",
        "--no-color",
        "--period",
        period,
        "--width",
        String(FRAME_WIDTH),
        "--height",
        String(FRAME_HEIGHT),
      ],
      30,
    )
    const out = res && res.ok ? cleanOutput(res.stdout) : ""
    if (out.trim()) return { lines: out.split("\n") }
    let why = "no output"
    if (res) {
      why = res.error || cleanOutput(res.stderr) || cleanOutput(res.stdout) || "exit code " + res.code
    }
    why = String(why)
    if (why.length > 700) why = why.slice(-700)
    return { lines: null, error: why }
  }

  // ---- state transitions ---------------------------------------------------
  async function loadFrame() {
    const my = ++attempt
    screen = "loading"
    fire()
    let result
    try {
      result = await fetchFrame()
    } catch (err) {
      result = { lines: null, error: String(err) }
    }
    if (my !== attempt) return
    if (result.lines) {
      frameLines = result.lines
      errorText = ""
      screen = "dashboard"
    } else {
      errorText = result.error
      screen = "error"
    }
    fire()
  }

  async function start(forceSettings) {
    const my = ++attempt
    screen = "loading"
    setupError = ""
    fire()
    let loaded
    try {
      loaded = await readSettings()
    } catch (_) {
      loaded = { language: "ru", currency: "USD", display: "both", complete: false }
    }
    if (my !== attempt) return
    settings = { language: loaded.language, currency: loaded.currency, display: loaded.display }
    if (!loaded.complete || forceSettings) {
      draft = { language: settings.language, currency: settings.currency, display: settings.display }
      setupMode = !loaded.complete
      step = 0
      screen = "setup"
      fire()
      return
    }
    await loadFrame()
  }

  async function saveDraft() {
    const my = ++attempt
    screen = "saving"
    setupError = ""
    fire()
    let res = null
    try {
      res = await runPython(
        [
          "--set",
          "language=" + draft.language,
          "currency=" + draft.currency,
          "display=" + draft.display,
        ],
        20,
      )
    } catch (err) {
      res = { ok: false, error: String(err) }
    }
    if (my !== attempt) return
    if (!res || !res.ok) {
      const t = dictionary(draft.language)
      const detail =
        (res && (res.error || cleanOutput(res.stderr) || cleanOutput(res.stdout))) ||
        "exit code " + (res && res.code)
      setupError = t.saveError + " " + String(detail).slice(-320)
      screen = "setup"
      fire()
      return
    }
    settings = { language: draft.language, currency: draft.currency, display: draft.display }
    setupMode = false
    await loadFrame()
  }

  function openDialog(periodArg) {
    const parsed = parsePeriod(periodArg)
    if (parsed) period = parsed
    dialog.Open(DIALOG_ID)
    void start(false)
  }

  function selectPeriod(next) {
    if (next === period && screen === "dashboard") return
    period = next
    void loadFrame()
  }

  function openSettings() {
    draft = { language: settings.language, currency: settings.currency, display: settings.display }
    setupMode = false
    step = 0
    setupError = ""
    screen = "setup"
    fire()
  }

  function cancelSettings() {
    setupError = ""
    screen = frameLines.length ? "dashboard" : "error"
    fire()
  }

  // ---- UI ------------------------------------------------------------------
  function optionButtons(view, field, current, options) {
    return options.map(([value, label]) =>
      ui.button({
        key: "opt-" + field + "-" + value,
        text: label,
        size: "small",
        variant: current === value ? "primary" : "outline",
        pressed: current === value,
        onPress: view.Handler(() => {
          if (draft[field] === value) return
          draft[field] = value
          fire()
        }),
      }),
    )
  }

  function languageOptions() {
    return LANGUAGE_OPTIONS
  }

  function currencyOptions(t) {
    return [
      ["USD", t.optUsd],
      ["RUB", t.optRub],
    ]
  }

  function displayOptions(t) {
    return [
      ["both", t.optBoth],
      ["tokens", t.optTokens],
      ["money", t.optMoney],
    ]
  }

  function fieldBlock(view, field, title, current, options) {
    return ui.col({ gap: 6 }, [
      ui.text(title, { size: 12, weight: "semibold", color: "text-weak" }),
      ui.row({ gap: 6, wrap: true }, optionButtons(view, field, current, options)),
    ])
  }

  function buildSetup(view, t) {
    const errorNode = setupError
      ? ui.text(setupError, { color: "status-danger", wrap: true, selectable: true })
      : null

    if (setupMode) {
      const steps = [
        { field: "language", title: t.qLanguage, note: t.qLanguageNote, options: languageOptions() },
        { field: "currency", title: t.qCurrency, note: t.qCurrencyNote, options: currencyOptions(t) },
        { field: "display", title: t.qDisplay, note: t.qDisplayNote, options: displayOptions(t) },
      ]
      const index = Math.max(0, Math.min(step, steps.length - 1))
      const cur = steps[index]
      const actions = []
      if (index > 0) {
        actions.push(
          ui.button({
            key: "back",
            text: t.back,
            variant: "ghost",
            disabled: screen === "saving",
            onPress: view.Handler(() => {
              step = index - 1
              fire()
            }),
          }),
        )
      }
      if (index < steps.length - 1) {
        actions.push(
          ui.button({
            key: "next",
            text: t.next,
            variant: "primary",
            onPress: view.Handler(() => {
              step = index + 1
              fire()
            }),
          }),
        )
      } else {
        actions.push(
          ui.button({
            key: "save",
            text: t.save,
            variant: "primary",
            loading: screen === "saving",
            onPress: view.Handler(() => {
              void saveDraft()
            }),
          }),
        )
      }
      return ui.col({ w: "full", h: "full", gap: 18, pad: 8, scrollY: true }, [
        ui.text(t.setupTitle, { size: 18, weight: "semibold" }),
        ui.text(t.step.replace("{n}", String(index + 1)).replace("{total}", String(steps.length)), {
          size: 12,
          color: "text-weak",
        }),
        ui.col({ gap: 10 }, [
          ui.text(cur.title, { size: 15, weight: "semibold" }),
          ui.row({ gap: 6, wrap: true }, optionButtons(view, cur.field, draft[cur.field], cur.options)),
          ui.text(cur.note, { size: 12, color: "text-weak", wrap: true, maxW: 720 }),
        ]),
        errorNode,
        ui.row({ gap: 8, wrap: true }, actions),
      ].filter(Boolean))
    }

    return ui.col({ w: "full", h: "full", gap: 16, pad: 8, scrollY: true }, [
      ui.text(t.settingsTitle, { size: 18, weight: "semibold" }),
      fieldBlock(view, "language", t.language, draft.language, languageOptions()),
      fieldBlock(view, "currency", t.currency, draft.currency, currencyOptions(t)),
      fieldBlock(view, "display", t.display, draft.display, displayOptions(t)),
      ui.text(t.note, { size: 12, color: "text-weak", wrap: true, maxW: 720 }),
      errorNode,
      ui.row({ gap: 8, wrap: true }, [
        ui.button({
          key: "save",
          text: t.save,
          variant: "primary",
          loading: screen === "saving",
          onPress: view.Handler(() => {
            void saveDraft()
          }),
        }),
        ui.button({
          key: "cancel",
          text: t.cancel,
          variant: "ghost",
          disabled: screen === "saving",
          onPress: view.Handler(() => cancelSettings()),
        }),
      ]),
    ].filter(Boolean))
  }

  function buildDashboard(view, t) {
    const busy = screen === "loading" || screen === "idle"
    const toolbar = ui.row({ w: "full", gap: 8, align: "center", wrap: true }, [
      ui.row({ gap: 4, align: "center", wrap: true }, PERIODS.map((p) =>
        ui.pill({
          key: "period-" + p,
          text: t.periods[p],
          pressed: p === period,
          onPress: view.Handler(() => selectPeriod(p)),
        }),
      )),
      ui.row({ gap: 6, align: "center" }, [
        ui.button({
          key: "refresh",
          text: t.refresh,
          variant: "neutral",
          size: "small",
          disabled: busy,
          onPress: view.Handler(() => {
            void loadFrame()
          }),
        }),
        ui.button({
          key: "settings",
          text: t.settings,
          variant: "neutral",
          size: "small",
          disabled: busy,
          onPress: view.Handler(() => openSettings()),
        }),
      ]),
    ])

    let body
    if (busy) {
      body = ui.row(
        { key: "loading", w: "full", grow: 1, minH: 0, gap: 10, align: "center", justify: "center" },
        [ui.loader({ size: 18 }), ui.text(t.loading, { color: "text-weak" })],
      )
    } else if (screen === "error") {
      body = ui.col(
        { key: "error", w: "full", grow: 1, minH: 0, gap: 12, align: "center", justify: "center", pad: 12 },
        [
          ui.text(t.errorTitle, { size: 16, weight: "semibold" }),
          ui.text(errorText, { color: "status-danger", wrap: true, selectable: true, maxW: 680 }),
          ui.button({
            key: "retry",
            text: t.retry,
            variant: "primary",
            onPress: view.Handler(() => {
              void loadFrame()
            }),
          }),
        ],
      )
    } else {
      body = ui.col(
        {
          key: "frame",
          w: "full",
          grow: 1,
          minH: 0,
          scrollY: true,
          scrollX: true,
          pad: 10,
          fill: "surface-1",
          radius: 8,
        },
        [
          ui.text(frameLines.join("\n"), {
            mono: true,
            size: 11,
            lineHeight: 15,
            noWrap: true,
            selectable: true,
            color: "text-base",
          }),
        ],
      )
    }

    return ui.col({ w: "full", h: "full", gap: 10, minH: 0 }, [toolbar, body])
  }

  // ---- contributions -------------------------------------------------------
  ctx.AddDialog({
    id: DIALOG_ID,
    title: "Token Meter",
    size: "x-large",
    render(view) {
      return view.Memo("token-meter", changed.Version(), () => {
        const editing = screen === "setup" || screen === "saving"
        const t = dictionary(editing ? draft.language : settings.language)
        if (editing) return buildSetup(view, t)
        return buildDashboard(view, t)
      })
    },
  })

  const commands = [
    { id: "tokens", name: "tokens", hidden: false },
    { id: "tok", name: "tok", hidden: true },
    { id: "tok-ru", name: "токены", hidden: true },
    { id: "tok-ru-short", name: "ток", hidden: true },
  ]
  for (const cmd of commands) {
    ctx.AddCommand({
      id: cmd.id,
      title: "Token Meter: токены и балансы",
      description:
        "Расход токенов и балансы AI-провайдеров за период. Открывается окно; запрос к модели не отправляется, токены не тратятся.",
      keywords: "token meter tokens токены ток расход траты баланс балансы стоимость валюта usage cost balance spend",
      group: "Token Meter",
      order: 1,
      slash: { name: cmd.name, arguments: true },
      hidden: cmd.hidden,
      run: (input) => {
        openDialog(input)
        return true
      },
    })
  }

  ctx.Disposing.Connect(() => {
    attempt++
    try {
      if (dialog.IsOpen(DIALOG_ID)) dialog.Close()
    } catch (_) {
      // the host is shutting down; nothing to close
    }
  })
})
