/** @jsxImportSource @opentui/solid */
/**
 * Token Meter — TUI plugin for OpenCode 2.x (Rune desktop and `opencode` CLI).
 *
 * Registers short slash commands in the terminal UI:
 *   /tokens  /tok   (English)
 *   /токены  /ток   (Russian)
 *
 * The command is handled entirely inside the TUI: it never becomes a chat
 * message, so no model request is made and no tokens are spent. It works even
 * when the provider balance is zero, because the data comes from the local
 * OpenCode database and the providers' balance APIs — the same code as the
 * `python -m tokemeter` CLI.
 *
 * Optional argument picks the period: today, 7d, 30d, all
 * (e.g. `/tokens 30d`).
 *
 * Keys inside the window: 1-4 switch the period, R / К refreshes, Q / Й or Esc closes.
 */
import { Plugin } from "@opencode/plugin/tui"
import { useKeyboard } from "@opentui/solid"
import { createSignal, getOwner, onCleanup } from "solid-js"
import { spawn } from "node:child_process"
import { join } from "node:path"

const ENGLISH = ["tokens", "tok"]
const RUSSIAN = ["токены", "ток"]
const COMMAND_NAMES = [...ENGLISH, ...RUSSIAN]

const PERIODS = ["today", "7d", "30d", "all"] as const
const PERIOD_BY_KEY: Record<string, (typeof PERIODS)[number]> = {
  "1": "today",
  "2": "7d",
  "3": "30d",
  "4": "all",
}
const PERIOD_ALIASES: Record<string, (typeof PERIODS)[number]> = {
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
}

const ANSI = /\x1b\[[0-9;?]*[ -/]*[@-~]/g

type Period = (typeof PERIODS)[number]
type RunResult = { output: string[] } | { error: string }

function pythonCandidates(options: Record<string, unknown>): string[][] {
  if (options.python) return [String(options.python).split(/\s+/).filter(Boolean)]
  if (process.platform === "win32") return [["py", "-3"], ["python"], ["python3"]]
  return [["python3"], ["python"]]
}

function moduleDir(context: any): string {
  const options = (context.options ?? {}) as Record<string, unknown>
  if (typeof options.modulePath === "string" && options.modulePath) return options.modulePath
  if (process.env.TOKEN_METER_HOME) return process.env.TOKEN_METER_HOME
  // The plugin lives in <repo>/opencode-plugin, so its parent is the repo root.
  return join(import.meta.dir, "..")
}

function frameSize(context: any): { width: number; height: number } {
  const renderer = context.renderer ?? {}
  const cols = Number(renderer.width) || Number(process.stdout.columns) || 100
  const rows = Number(renderer.height) || Number(process.stdout.rows) || 40
  return {
    // Leave a margin so the frame does not wrap inside the dialog padding.
    width: Math.max(56, Math.min(104, cols - 4)),
    // Leave room for the dialog chrome around the frame.
    height: Math.max(14, Math.min(46, rows - 8)),
  }
}

function runOnce(command: string[], args: string[], cwd: string): Promise<{ code: number | null; stdout: string; stderr: string; missing: boolean }> {
  return new Promise((resolve) => {
    let stdout = ""
    let stderr = ""
    let settled = false
    const done = (value: { code: number | null; stdout: string; stderr: string; missing: boolean }) => {
      if (settled) return
      settled = true
      resolve(value)
    }
    let child: ReturnType<typeof spawn>
    try {
      child = spawn(command[0], [...command.slice(1), ...args], {
        cwd,
        windowsHide: true,
        env: { ...process.env, PYTHONUTF8: "1", PYTHONIOENCODING: "utf-8", PYTHONUNBUFFERED: "1" },
        stdio: ["ignore", "pipe", "pipe"],
      })
    } catch (error: any) {
      done({ code: null, stdout: "", stderr: String(error?.message ?? error), missing: error?.code === "ENOENT" })
      return
    }
    const timer = setTimeout(() => {
      try {
        child.kill()
      } catch {
        // ignore
      }
      done({ code: null, stdout, stderr: stderr + "\ntimeout", missing: false })
    }, 30000)
    child.stdout?.on("data", (chunk: Buffer) => (stdout += chunk.toString("utf8")))
    child.stderr?.on("data", (chunk: Buffer) => (stderr += chunk.toString("utf8")))
    child.on("error", (error: any) => {
      clearTimeout(timer)
      done({ code: null, stdout, stderr: String(error?.message ?? error), missing: error?.code === "ENOENT" })
    })
    child.on("close", (code: number | null) => {
      clearTimeout(timer)
      done({ code, stdout, stderr, missing: false })
    })
  })
}

async function runMeter(context: any, period: Period): Promise<RunResult> {
  const options = (context.options ?? {}) as Record<string, unknown>
  const cwd = moduleDir(context)
  const { width, height } = frameSize(context)
  const args = [
    "-m",
    "tokemeter",
    "--once",
    "--no-color",
    "--period",
    period,
    "--width",
    String(width),
    "--height",
    String(height),
  ]

  let lastError = ""
  for (const candidate of pythonCandidates(options)) {
    const result = await runOnce(candidate, args, cwd)
    if (result.missing) continue
    if (result.code === 0 && result.stdout.trim()) {
      const lines = result.stdout.replace(ANSI, "").replace(/\r\n/g, "\n").replace(/\s+$/, "").split("\n")
      return { output: lines }
    }
    lastError = (result.stderr || result.stdout || "").trim() || `python exited with code ${result.code}`
    // Python was found: do not try other interpreters, the error is meaningful.
    break
  }
  if (!lastError) lastError = "Python 3.10+ not found (tried py -3, python, python3)"
  return { error: lastError.split("\n").slice(-3).join(" ").slice(0, 400) }
}

function parsePeriod(name: string, arg: string | undefined): Period | undefined {
  // Commands may be typed in either layout by mistake only in the argument;
  // the command name itself must match exactly.
  if (!COMMAND_NAMES.includes(name)) return undefined
  if (!arg) return "7d"
  const key = arg.toLowerCase()
  return PERIOD_ALIASES[key] ?? "7d"
}

export default Plugin.define({
  id: "token-meter",
  setup(context: any) {
    const options = (context.options ?? {}) as Record<string, unknown>
    const defaultPeriod: Period = (PERIOD_ALIASES[String(options.period ?? "7d")] ?? "7d") as Period

    let disposeMount: (() => void) | undefined
    let open = false

    const openMeter = (initial?: Period) => {
      if (open) return
      open = true
      let closed = false
      let current: Period = initial ?? defaultPeriod
      const [lines, setLines] = createSignal<string[]>(["", "  Загрузка…"])

      const load = async (next: Period) => {
        current = next
        setLines(["", "  Загрузка…"])
        const result = await runMeter(context, next)
        if (closed) return
        if ("output" in result) {
          setLines(result.output)
        } else {
          setLines([
            "",
            "  Не удалось получить данные Token Meter.",
            "",
            "  " + result.error,
            "",
            "  Проверьте, что установлен Python 3.10+ и папка token-meter указана в cli.json (modulePath).",
          ])
        }
      }

      const Content = () => {
        useKeyboard((key: any) => {
          const name = String(key?.name ?? "")
          let handled = true
          if (PERIOD_BY_KEY[name]) {
            void load(PERIOD_BY_KEY[name])
          } else if (name === "r" || name === "к") {
            void load(current)
          } else if (name === "q" || name === "й") {
            context.ui.dialog.clear()
          } else {
            handled = false
          }
          if (handled) {
            // Keep the key away from the prompt, which takes focus back when
            // the dialog closes — otherwise "q" would be typed into the chat.
            key?.preventDefault?.()
            key?.stopPropagation?.()
          }
        })
        return (
          <box flexDirection="column">
            <text>{lines().join("\n")}</text>
          </box>
        )
      }

      context.ui.dialog.show(Content, () => {
        closed = true
        open = false
      })
      context.ui.dialog.set({ size: "xlarge", centered: true })
      void load(current)
    }

    const disposeApp = context.ui.slot({
      append: "app",
      render: () => {
        // The slot is mounted again when OpenCode reconnects to its server;
        // drop the previous mount's layers before registering new ones.
        disposeMount?.()
        const owner = getOwner() ?? undefined
        let disposed = false

        const disposePalette = context.keymap.layer(() => ({
          mode: "global",
          commands: [
            {
              id: "token-meter.open",
              title: "Token Meter: токены и балансы",
              group: "Token Meter",
              palette: true,
              slash: {
                name: "tokens",
                aliases: ["tok", "токены", "ток"],
              },
              run: () => openMeter(),
            },
          ],
        }))

        // Typed commands: this layer sits above OpenCode's textarea layer,
        // which would otherwise submit the prompt on Enter. The editor is
        // cleared before OpenCode sees Enter, so nothing goes to the model
        // and no tokens are spent.
        const disposeReturn = context.keymap.layer(() => ({
          priority: 1,
          commands: [
            {
              bind: "return",
              run: () => {
                const editor = context.renderer?.currentFocusedEditor
                const text = editor?.plainText ?? ""
                const trimmed = text.trim()
                if (!editor || !trimmed.startsWith("/")) return false
                const parts = trimmed.slice(1).split(/\s+/)
                const period = parsePeriod(parts[0] ?? "", parts[1])
                if (period === undefined) return false
                editor.clear()
                openMeter(period)
              },
            },
          ],
        }))

        const dispose = () => {
          if (disposed) return
          disposed = true
          for (const layer of [disposePalette, disposeReturn]) {
            try {
              if (typeof layer === "function") layer()
              else if (layer && typeof (layer as any)[Symbol.dispose] === "function") (layer as any)[Symbol.dispose]()
              else if (layer && typeof (layer as any).dispose === "function") (layer as any).dispose()
            } catch {
              // layer may already be gone
            }
          }
          if (disposeMount === dispose) disposeMount = undefined
        }
        disposeMount = dispose
        if (owner) onCleanup(dispose)
        return null
      },
    })

    return () => {
      disposeMount?.()
      disposeApp?.()
    }
  },
})
