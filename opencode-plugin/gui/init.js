/**
 * Token Meter - GUI plugin for OpenCode Desktop (Rune).
 *
 * Adds the slash commands /tokens, /tok, /токены and /ток (plus the palette
 * entries). Each command opens a dialog with the Token Meter dashboard drawn
 * with native OpenCode components (cards, pills, buttons, typography) and the
 * app's semantic theme colours, so the window looks like the rest of Rune in
 * any theme, light or dark. No request is sent to the model, so no tokens are
 * spent and the command works even with a zero balance.
 *
 * The numbers come from `python -m tokemeter --json`: Python does all
 * translation, formatting and currency conversion and returns a `view` block
 * of ready-to-show strings; this file only lays them out. The terminal frame
 * (`--once`) is still used by the TUI part and by the terminal dashboard.
 *
 * The window has two tabs: "Overview" (period totals, providers, models and
 * account balances) and "All providers" (every provider OpenCode knows about,
 * how much is left and, when the provider reports a periodic limit, how long
 * until it resets).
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
const ANSI = /\x1b\[[0-9;?]*[ -/]*[@-~]/g
const AUTHOR = "Steepmen15"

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
    tabOverview: "Обзор",
    tabAllProviders: "Все провайдеры",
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
    product: "Token Meter",
    tagline: "расход токенов и балансы AI-провайдеров",
    by: "by",
    warnings: "Предупреждения",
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
    tabOverview: "Overview",
    tabAllProviders: "All providers",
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
    product: "Token Meter",
    tagline: "AI token usage and provider balances",
    by: "by",
    warnings: "Warnings",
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

// ---- design tokens ---------------------------------------------------------
// Only semantic theme colours are used (no hex values), so every card, label
// and figure follows the current OpenCode theme and light/dark scheme.

const CARD = Object.freeze({
  border: "border-weak",
  borderWidth: 1,
  radius: 12,
  fill: "surface-1",
  px: 16,
  py: 14,
  gap: 12,
  w: "full",
  shrink: true,
  minW: 0,
})

const CAPTION = Object.freeze({
  size: 11,
  weight: "semibold",
  tracking: 0.8,
  color: "text-weaker",
  noWrap: true,
})

// Fixed widths (points) of the numeric columns in the provider table.
const COL_WIDTH = { total: 78, requests: 62, input: 76, output: 82, cache_read: 84, cache_write: 74, cost: 100 }
// Fixed widths (points) of the numeric columns in the models table.
const MODEL_COL_WIDTH = { total: 84, requests: 70, cost: 104 }
// Fixed widths (points) of the columns in the "All providers" table.
const ALL_COL_WIDTH = { name: 300, remaining: 140, reset: 140 }

function dictionary(language) {
  return language === "en" ? TEXT.en : TEXT.ru
}

function style(base, extra) {
  return extra ? Object.assign({}, base, extra) : base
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
  let tab = "overview" // overview | all
  let dashboard = null // the `view` block returned by `python -m tokemeter --json`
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
        const data = JSON.parse(String(res.stdout || "").trim().replace(/^\uFEFF/, ""))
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

  async function fetchDashboard() {
    const res = await runPython(["--json", "--period", period], 30)
    const out = res && res.ok ? cleanOutput(res.stdout) : ""
    if (out.trim()) {
      let payload = null
      try {
        payload = JSON.parse(out.replace(/^\uFEFF/, ""))
      } catch (_) {
        payload = null
      }
      if (payload && payload.view && typeof payload.view === "object") return { view: payload.view }
      return { view: null, error: "Unexpected output from Python: " + out.trim().slice(0, 400) }
    }
    let why = "no output"
    if (res) {
      why = res.error || cleanOutput(res.stderr) || cleanOutput(res.stdout) || "exit code " + res.code
    }
    why = String(why)
    if (why.length > 700) why = why.slice(-700)
    return { view: null, error: why }
  }

  // ---- state transitions ---------------------------------------------------
  async function loadDashboard() {
    const my = ++attempt
    screen = "loading"
    fire()
    let result
    try {
      result = await fetchDashboard()
    } catch (err) {
      result = { view: null, error: String(err) }
    }
    if (my !== attempt) return
    if (result.view) {
      dashboard = result.view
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
    await loadDashboard()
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
    await loadDashboard()
  }

  function openDialog(periodArg) {
    const parsed = parsePeriod(periodArg)
    if (parsed) period = parsed
    tab = "overview"
    dialog.Open(DIALOG_ID)
    void start(false)
  }

  function selectPeriod(next) {
    if (next === period && screen === "dashboard") return
    period = next
    void loadDashboard()
  }

  function selectTab(next) {
    const value = next === "all" ? "all" : "overview"
    if (value === tab) return
    tab = value
    fire()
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
    screen = dashboard ? "dashboard" : "error"
    fire()
  }

  // ---- small building blocks for the native dashboard ----------------------

  function hairline() {
    return ui.box({ w: "full", h: 1, fill: "border-weak" })
  }

  function toneColor(tone) {
    if (tone === "good") return "status-success"
    if (tone === "warn") return "status-warning"
    if (tone === "dim") return "text-weaker"
    return "text-base"
  }

  function numCell(value, width, extra) {
    const base = { w: width, textAlign: "end", size: 12.5, lineHeight: 17, noWrap: true, tabular: true }
    if (value === null || value === undefined) {
      return ui.text("—", style(base, { color: "text-weaker" }))
    }
    return ui.text(String(value), style(base, Object.assign({ color: "text-base" }, extra || {})))
  }

  function headCell(title, width) {
    return ui.text(title, {
      w: width,
      textAlign: "end",
      size: 11,
      weight: "semibold",
      tracking: 0.6,
      color: "text-weaker",
      noWrap: true,
    })
  }

  function brandRow(d) {
    return ui.row({ w: "full", align: "center", gap: 10, wrap: true }, [
      ui.row({ align: "center", gap: 8, grow: 1, minW: 0 }, [
        ui.text("●", { color: "accent", size: 13, lineHeight: 16, noWrap: true }),
        ui.text("TOKEN METER", {
          size: 14,
          weight: "bold",
          tracking: 1.2,
          color: "text-strong",
          noWrap: true,
        }),
        ui.text(d.tagline, { size: 12.5, color: "text-weak", grow: 1, minW: 0, truncate: true, noWrap: true }),
      ]),
      ui.text(d.updated, { size: 11.5, color: "text-weaker", noWrap: true }),
    ])
  }

  function metricBlock(value, suffix, opts) {
    const o = opts || {}
    const big = Boolean(o.big)
    return ui.row({ align: "end", gap: 6, minW: 0 }, [
      ui.text(String(value), {
        size: big ? 30 : 22,
        lineHeight: big ? 34 : 26,
        weight: "semibold",
        color: "text-strong",
        tabular: true,
        noWrap: true,
      }),
      suffix
        ? ui.text(suffix, { size: 12.5, color: "text-weak", pb: big ? 6 : 3, noWrap: true })
        : null,
    ].filter(Boolean))
  }

  function summaryCard(d) {
    const tot = d.totals
    const nodes = [ui.text(d.heading, style(CAPTION, { size: 11.5 }))]
    if (!tot) {
      nodes.push(ui.text(d.empty_text, { size: 13, color: "text-weak", wrap: true }))
      return ui.col(CARD, nodes)
    }
    const hasTokens = tot.tokens !== null && tot.tokens !== undefined
    const metrics = []
    if (hasTokens) metrics.push(metricBlock(tot.tokens, tot.tokens_word, { big: true }))
    if (tot.requests !== null && tot.requests !== undefined) {
      metrics.push(metricBlock(tot.requests, tot.requests_word, {}))
    }
    if (tot.cost) metrics.push(metricBlock(tot.cost, null, { big: !hasTokens }))
    if (metrics.length) {
      nodes.push(ui.row({ w: "full", gap: 36, wrap: true, align: "end", pt: 2 }, metrics))
    }
    const breakdown = Array.isArray(tot.breakdown) ? tot.breakdown : []
    if (breakdown.length) {
      nodes.push(hairline())
      const stats = breakdown.map((item) =>
        ui.col({ gap: 2, minW: 78 }, [
          ui.text(item.label, { size: 11.5, color: "text-weak", noWrap: true }),
          ui.text(item.value, {
            size: 13.5,
            weight: "medium",
            color: "text-strong",
            tabular: true,
            noWrap: true,
          }),
        ]),
      )
      if (tot.without) {
        stats.push(
          ui.row({ grow: 1, minW: 120, justify: "end", align: "end" }, [
            ui.text(tot.without, { size: 11.5, color: "text-weaker", truncate: true, noWrap: true }),
          ]),
        )
      }
      nodes.push(ui.row({ w: "full", gap: 20, wrap: true, align: "end", pt: 2 }, stats))
    }
    return ui.col(CARD, nodes)
  }

  function providersCard(d) {
    const table = d.providers
    if (!table || !Array.isArray(table.rows) || !table.rows.length) return null
    const cols = Array.isArray(table.columns) ? table.columns : []
    if (!cols.length) return null
    const header = ui.row(
      { w: "full", gap: 10, align: "center", pb: 3 },
      [
        ui.text(table.name_title || "PROVIDER", style(CAPTION, { grow: 1, minW: 116, truncate: true })),
      ].concat(cols.map((c) => headCell(c.title, COL_WIDTH[c.key] || 84))),
    )
    const block = [header, hairline()]
    table.rows.forEach((row, index) => {
      if (index) block.push(hairline())
      block.push(
        ui.row(
          { w: "full", gap: 10, align: "center", py: 8 },
          [
            ui.text(row.name, {
              grow: 1,
              minW: 116,
              size: 13.5,
              weight: "semibold",
              color: "text-interactive",
              noWrap: true,
              truncate: true,
            }),
          ].concat(
            cols.map((c) =>
              numCell(
                row[c.key],
                COL_WIDTH[c.key] || 84,
                c.key === "total" ? { weight: "semibold", color: "text-strong", size: 13 } : null,
              ),
            ),
          ),
        ),
      )
    })
    return ui.col(CARD, [ui.text(table.heading, CAPTION), ui.col({ w: "full", gap: 0 }, block)])
  }

  function notesBlock(d) {
    const notes = Array.isArray(d.notes) ? d.notes : []
    if (!notes.length) return null
    return ui.col(
      { w: "full", gap: 5, px: 4 },
      notes.map((note) =>
        ui.row({ w: "full", gap: 8, align: "start" }, [
          ui.text("!", { size: 12, weight: "bold", color: "status-warning", noWrap: true }),
          ui.text(note, { size: 12, color: "text-weak", grow: 1, minW: 0, wrap: true }),
        ]),
      ),
    )
  }

  function modelsCard(d) {
    const table = d.models
    if (!table || !Array.isArray(table.groups) || !table.groups.length) return null
    const cols = Array.isArray(table.columns) ? table.columns : []
    if (!cols.length) return null
    const nodes = [
      ui.row(
        { w: "full", gap: 10, align: "center", pb: 3 },
        [
          ui.text(table.name_title || "MODEL", style(CAPTION, { grow: 1, minW: 140, truncate: true })),
        ].concat(cols.map((c) => headCell(c.title, MODEL_COL_WIDTH[c.key] || 84))),
      ),
      hairline(),
    ]
    table.groups.forEach((group, gi) => {
      if (gi) nodes.push(hairline())
      nodes.push(
        ui.row(
          { w: "full", gap: 8, align: "center", pt: 10, pb: 2 },
          [
            ui.text(group.name, { size: 12.5, weight: "semibold", color: "text-strong", noWrap: true }),
            group.source
              ? ui.text("· " + group.source, {
                  size: 11.5,
                  color: "text-weaker",
                  grow: 1,
                  minW: 0,
                  truncate: true,
                  noWrap: true,
                })
              : null,
          ].filter(Boolean),
        ),
      )
      group.rows.forEach((row) => {
        nodes.push(
          ui.row(
            { w: "full", gap: 10, align: "center", py: 5 },
            [
              ui.text(row.model, {
                grow: 1,
                minW: 140,
                size: 12.5,
                color: "text-base",
                noWrap: true,
                truncate: true,
              }),
            ].concat(
              cols.map((c) =>
                numCell(
                  row[c.key],
                  MODEL_COL_WIDTH[c.key] || 84,
                  c.key === "total" ? { weight: "semibold", color: "text-strong" } : null,
                ),
              ),
            ),
          ),
        )
      })
    })
    return ui.col(CARD, [ui.text(table.heading, CAPTION), ui.col({ w: "full", gap: 0 }, nodes)])
  }

  function allProvidersCard(d) {
    const table = d.all_providers
    if (!table || !Array.isArray(table.rows)) return null
    // Only connected providers are listed; there is no status column — the
    // table goes straight to what is left (currency) and until when (time).
    // Drawn with rows/cells like the providers and models tables: the native
    // ui.table widget sized itself wider than the dialog and pushed the other
    // columns (and the footer) past the right edge.
    const cols = Array.isArray(table.columns) ? table.columns : []
    const rest = cols.filter((c) => c && (c.key === "remaining" || c.key === "reset"))
    if (!rest.length) return null
    const nameCol = cols.find((c) => c && c.key === "name")
    const nameTitle = (nameCol && nameCol.title) || "PROVIDER"
    // Every column has a fixed width and nothing uses grow: a flexible cell
    // inside a scrolling column made the row as wide as its unwrapped content,
    // so the numeric cells ended up past the right edge of the card.
    const widthOf = (key) => ALL_COL_WIDTH[key] || 140
    const nodes = [ui.text(table.heading || "", CAPTION)]
    if (!table.rows.length) {
      nodes.push(ui.text(table.none || "—", { size: 12.5, color: "text-weak", wrap: true }))
    } else {
      const block = [
        ui.row(
          { w: "full", gap: 10, align: "center", pb: 3 },
          [
            ui.text(nameTitle, style(CAPTION, { w: ALL_COL_WIDTH.name, truncate: true, noWrap: true })),
          ].concat(rest.map((c) => headCell(c.title || c.key, widthOf(c.key)))),
        ),
        hairline(),
      ]
      table.rows.forEach((row, index) => {
        if (index) block.push(hairline())
        block.push(
          ui.row(
            { key: "all-row-" + String(row.id), w: "full", gap: 10, align: "center", py: 7 },
            [
              ui.text(row.name, {
                w: ALL_COL_WIDTH.name,
                size: 13.5,
                weight: "semibold",
                color: "text-interactive",
                noWrap: true,
                truncate: true,
              }),
            ].concat(
              rest.map((c) => {
                const value = row[c.key]
                const tone = c.key === "remaining" ? row.remaining_tone : row.reset_tone
                const dim = value === null || value === undefined || value === "—" || tone === "dim"
                return ui.text(value === null || value === undefined ? "—" : String(value), {
                  w: widthOf(c.key),
                  textAlign: "end",
                  size: 12.5,
                  lineHeight: 17,
                  noWrap: true,
                  tabular: true,
                  color: dim ? "text-weaker" : c.key === "remaining" ? "text-strong" : "text-base",
                })
              }),
            ),
          ),
        )
      })
      nodes.push(ui.col({ w: "full", gap: 0 }, block))
    }
    if (table.note) {
      // A direct child of the card column: text wraps by default in a column
      // and cannot widen the card the way a one-line row did.
      nodes.push(
        ui.text(table.note, {
          w: "full",
          size: 11.5,
          lineHeight: 16,
          color: "text-weaker",
          wrap: true,
          minW: 0,
        }),
      )
    }
    return ui.col(CARD, nodes)
  }

  function accountCard(item) {
    const lines = Array.isArray(item.lines) ? item.lines : []
    const rows = lines.map((line) =>
      ui.row({ w: "full", gap: 10, align: "start" }, [
        ui.text(line.label, {
          w: 136,
          size: 12,
          lineHeight: 17,
          color: "text-weak",
          noWrap: true,
          truncate: true,
        }),
        ui.text(
          String(line.value),
          style(
            {
              grow: 1,
              minW: 0,
              size: 12.5,
              lineHeight: 17,
              color: toneColor(line.tone),
              tabular: true,
              wrap: true,
            },
            line.tone === "normal" || line.tone === "good" ? { weight: "medium" } : null,
          ),
        ),
      ]),
    )
    return ui.col(style(CARD, { px: 14, py: 12, gap: 8 }), [
      ui.row({ w: "full", gap: 8, align: "center" }, [
        ui.text("●", { size: 10, color: item.ok ? "status-success" : "status-warning", noWrap: true }),
        ui.text(item.name, {
          grow: 1,
          minW: 0,
          size: 13.5,
          weight: "semibold",
          color: "text-strong",
          noWrap: true,
          truncate: true,
        }),
      ]),
      ui.col({ w: "full", gap: 5 }, rows),
    ])
  }

  function accountsSection(d) {
    const acc = d.accounts || { items: [] }
    const nodes = [
      ui.row({ w: "full", gap: 12, align: "center", wrap: true }, [
        ui.text(acc.heading || "", style(CAPTION, { grow: 1, minW: 120 })),
        acc.rate ? ui.text(acc.rate, { size: 11.5, color: "text-weaker", noWrap: true }) : null,
      ].filter(Boolean)),
    ]
    const items = Array.isArray(acc.items) ? acc.items : []
    if (!items.length) {
      nodes.push(ui.text(acc.none || "", { size: 12.5, color: "text-weak", wrap: true }))
      return ui.col({ w: "full", gap: 10 }, nodes)
    }
    nodes.push(
      ui.col(
        { w: "full", cols: items.length > 1 ? 2 : 1, gap: 12, align: "start" },
        items.map((item) => accountCard(item)),
      ),
    )
    return ui.col({ w: "full", gap: 10 }, nodes)
  }

  function warningsBlock(d, t) {
    const warnings = Array.isArray(d.warnings) ? d.warnings : []
    if (!warnings.length) return null
    return ui.col(
      { w: "full", gap: 6, fill: "status-warning-bg", radius: 10, px: 14, py: 10 },
      [ui.text(t.warnings, { size: 12, weight: "semibold", color: "status-warning" })].concat(
        warnings.map((w) => ui.text("• " + w, { size: 12, color: "text-base", wrap: true })),
      ),
    )
  }

  function footerRow(t) {
    return ui.row({ key: "footer", w: "full", align: "center", justify: "between", gap: 8, pt: 2 }, [
      ui.row({ gap: 6, align: "center" }, [
        ui.text("●", { size: 10, color: "text-weaker", noWrap: true }),
        ui.text(t.product, { size: 11.5, color: "text-weaker", noWrap: true }),
      ]),
      ui.row({ gap: 4, align: "center" }, [
        ui.text(t.by, { size: 11.5, color: "text-weaker", noWrap: true }),
        ui.text(AUTHOR, { size: 11.5, weight: "semibold", tracking: 0.3, color: "text-weak", noWrap: true }),
      ]),
    ])
  }

  // ---- setup / settings screens --------------------------------------------

  function optionButtons(view, field, current, options) {
    return options.map(([value, label]) =>
      ui.button({
        key: "opt-" + field + "-" + value,
        text: label,
        size: "normal",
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
    return ui.col({ gap: 8 }, [
      ui.text(title, { size: 12.5, weight: "semibold", color: "text-weak" }),
      ui.row({ gap: 8, wrap: true }, optionButtons(view, field, current, options)),
    ])
  }

  function setupBrand(t) {
    return ui.row({ w: "full", align: "center", gap: 8 }, [
      ui.text("●", { color: "accent", size: 13, lineHeight: 16, noWrap: true }),
      ui.text("TOKEN METER", { size: 14, weight: "bold", tracking: 1.2, color: "text-strong", noWrap: true }),
      ui.text(t.tagline, { size: 12.5, color: "text-weak", grow: 1, minW: 0, truncate: true, noWrap: true }),
    ])
  }

  function buildSetup(view, t) {
    const errorNode = setupError
      ? ui.text(setupError, { color: "status-danger", wrap: true, selectable: true, size: 12.5 })
      : null

    let card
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
      card = ui.col(style(CARD, { gap: 16, px: 20, py: 18 }), [
        ui.row({ w: "full", align: "center", gap: 10, wrap: true }, [
          ui.text(t.setupTitle, { size: 17, weight: "semibold", color: "text-strong", grow: 1, minW: 0 }),
          ui.text(
            t.step.replace("{n}", String(index + 1)).replace("{total}", String(steps.length)),
            { size: 12, color: "text-weaker", noWrap: true },
          ),
        ]),
        hairline(),
        ui.col({ gap: 12 }, [
          ui.text(cur.title, { size: 15, weight: "semibold", color: "text-strong", wrap: true }),
          ui.row({ gap: 8, wrap: true }, optionButtons(view, cur.field, draft[cur.field], cur.options)),
          ui.text(cur.note, { size: 12.5, lineHeight: 18, color: "text-weak", wrap: true, maxW: 720 }),
        ]),
        errorNode,
        ui.row({ gap: 8, wrap: true }, actions),
      ].filter(Boolean))
    } else {
      card = ui.col(style(CARD, { gap: 16, px: 20, py: 18 }), [
        ui.row({ w: "full", align: "center", gap: 10 }, [
          ui.text(t.settingsTitle, { size: 17, weight: "semibold", color: "text-strong", grow: 1, minW: 0 }),
        ]),
        hairline(),
        fieldBlock(view, "language", t.language, draft.language, languageOptions()),
        fieldBlock(view, "currency", t.currency, draft.currency, currencyOptions(t)),
        fieldBlock(view, "display", t.display, draft.display, displayOptions(t)),
        ui.text(t.note, { size: 12, lineHeight: 17, color: "text-weaker", wrap: true, maxW: 720 }),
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

    return ui.col({ w: "full", h: "full", gap: 12, pad: 16, minH: 0 }, [
      setupBrand(t),
      ui.col({ w: "full", grow: 1, shrink: true, minH: 0, scrollY: true, scrollX: true, gap: 12 }, [card]),
      footerRow(t),
    ])
  }

  // ---- dashboard screen ------------------------------------------------------

  function periodRow(view, t) {
    return ui.row(
      { key: "periods", w: "full", gap: 4, align: "center", wrap: true },
      PERIODS.map((p) =>
        ui.pill({
          key: "period-" + p,
          text: t.periods[p],
          pressed: p === period,
          onPress: view.Handler(() => selectPeriod(p)),
        }),
      ),
    )
  }

  function buildDashboard(view, t) {
    const busy = screen === "loading" || screen === "idle"
    // Native tab bar: "Overview" (period report) / "All providers".
    const tabBar = ui.tabs({
      key: "tabs",
      items: [
        { id: "overview", label: t.tabOverview },
        { id: "all", label: t.tabAllProviders },
      ],
      value: tab,
      variant: "pill",
      size: "small",
      onChange: view.Handler((event) => {
        selectTab(event && event.value ? event.value : "overview")
      }),
    })
    const toolbar = ui.col({ w: "full", gap: 8 }, [
      ui.row({ w: "full", gap: 8, align: "center", justify: "between", wrap: true }, [
        tabBar,
        ui.row({ gap: 6, align: "center" }, [
          ui.button({
            key: "refresh",
            text: t.refresh,
            variant: "neutral",
            size: "small",
            loading: screen === "loading",
            onPress: view.Handler(() => {
              void loadDashboard()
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
      ]),
      tab === "overview" ? periodRow(view, t) : null,
    ].filter(Boolean))

    const scrollBox = {
      w: "full",
      grow: 1,
      shrink: true,
      minH: 0,
      scrollY: true,
      scrollX: true,
      gap: 14,
      pb: 4,
    }

    let body
    if (busy) {
      body = ui.row(
        { key: "loading", w: "full", grow: 1, shrink: true, minH: 0, gap: 10, align: "center", justify: "center" },
        [ui.loader({ size: 18 }), ui.text(t.loading, { color: "text-weak", size: 13 })],
      )
    } else if (screen === "error" || !dashboard) {
      body = ui.col(
        {
          key: "error",
          w: "full",
          grow: 1,
          shrink: true,
          minH: 0,
          gap: 12,
          align: "center",
          justify: "center",
          pad: 12,
        },
        [
          ui.text(t.errorTitle, { size: 16, weight: "semibold", color: "text-strong" }),
          ui.text(errorText, {
            color: "status-danger",
            wrap: true,
            selectable: true,
            maxW: 680,
            size: 12.5,
            lineHeight: 18,
          }),
          ui.button({
            key: "retry",
            text: t.retry,
            variant: "primary",
            onPress: view.Handler(() => {
              void loadDashboard()
            }),
          }),
        ],
      )
    } else if (tab === "all") {
      // No horizontal scrolling on this tab: with scrollX the column sized
      // itself to its widest single-line child, so the note ran past the card
      // edge instead of wrapping. Everything here fits the dialog width, so
      // only vertical scrolling is enabled.
      const d = dashboard
      const content = [brandRow(d), warningsBlock(d, t), allProvidersCard(d)].filter(Boolean)
      body = ui.col(Object.assign({ key: "content-all" }, scrollBox, { scrollX: false }), content)
    } else {
      const d = dashboard
      const content = [
        brandRow(d),
        warningsBlock(d, t),
        summaryCard(d),
        providersCard(d),
        notesBlock(d),
        modelsCard(d),
        accountsSection(d),
      ].filter(Boolean)
      body = ui.col(Object.assign({ key: "content" }, scrollBox), content)
    }

    return ui.col({ w: "full", h: "full", gap: 12, pad: 16, minH: 0 }, [toolbar, body, footerRow(t)])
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
      keywords:
        "token meter tokens токены ток расход траты баланс балансы стоимость валюта usage cost balance spend",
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
