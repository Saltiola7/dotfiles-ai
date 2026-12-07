import { Plugin } from "@opencode/plugin"
import { execFile } from "node:child_process"
import { isAbsolute, join } from "node:path"
import { nextObserverState, type ObserverState } from "./diagnostics.ts"

const eventTypes = [
  "session.execution.started", "session.execution.succeeded",
  "session.execution.failed", "session.execution.interrupted",
  "session.shell.started", "session.shell.ended", "shell.created", "shell.exited",
  "experimental.job.updated",
] as const

function coordinator(args: string[]) {
  let active = false
  let pending = false
  let refs = 0
  let state: ObserverState = "ok"
  const signal = new AbortController()
  const sample = () => {
    if (signal.signal.aborted) return
    if (active) {
      pending = true
      return
    }
    pending = false
    active = true
    execFile("/usr/bin/python3", args, { signal: signal.signal, timeout: 18_000 }, (error, _stdout, stderr) => {
      active = false
      if (signal.signal.aborted) return
      const [next, message] = nextObserverState(state, Boolean(error), stderr)
      state = next
      if (message) console.warn(message)
      if (pending) sample()
    })
  }
  const timer = setInterval(sample, 60_000)
  timer.unref()
  sample()
  return {
    sample,
    retain() { refs++ },
    release() {
      if (--refs > 0) return false
      clearInterval(timer)
      signal.abort()
      return true
    },
  }
}

const key = Symbol.for("dotfiles-ai.opencode-idle-hold")
const processState = globalThis as typeof globalThis & { [key]?: ReturnType<typeof coordinator> }

export default Plugin.define({
  id: "dotfiles-ai.opencode-idle-hold",
  setup(ctx) {
    const { HOME, DOTFILES_AI_IDLE_HOLD_STATE: state, DOTFILES_AI_IDLE_HOLD_SPOOL: spool,
      DOTFILES_AI_IDLE_HOLD_REQUESTS: requests, DOTFILES_AI_IDLE_HOLD_REGISTRATION: registration } = process.env
    if (process.env.DOTFILES_AI_IDLE_HOLD_ENABLED !== "1" ||
      !HOME || !state || !spool || !requests || !registration ||
      ![HOME, state, spool, requests, registration].every(isAbsolute)) return
    const args = ["-I", join(HOME, ".local/share/dotfiles-ai/remote-agent-hold.py"),
      "--state", state, "--spool", spool, "--requests", requests, "--registration", registration]
    const shared = processState[key] ??= coordinator(args)
    shared.retain()
    const events = new AbortController()
    void (async () => {
      for await (const _ of ctx.event.subscribe({ types: [...eventTypes], signal: events.signal })) {
        shared.sample()
      }
    })().catch(() => {
      if (!events.signal.aborted) console.warn("OpenCode idle hold event stream unavailable")
    })
    return () => {
      events.abort()
      if (shared.release()) delete processState[key]
    }
  },
})
