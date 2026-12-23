import { Plugin } from "@opencode/plugin"
import { spawn } from "node:child_process"
import { randomUUID } from "node:crypto"
import { isAbsolute, join } from "node:path"

const types = [
  "session.execution.started", "session.execution.succeeded",
  "session.execution.failed", "session.execution.interrupted",
  "permission.asked", "permission.replied",
  "form.created", "form.replied", "form.cancelled",
] as const

const opaque = (value: unknown): value is string =>
  typeof value === "string" && /^[A-Za-z0-9_.:-]{1,128}$/.test(value)

function project(event: unknown, stream: string) {
  if (typeof event !== "object" || event === null) return
  const row = event as Record<string, unknown>
  if (!types.includes(row.type as typeof types[number]) || !opaque(row.id) ||
      !Number.isSafeInteger(row.created) || typeof row.data !== "object" || row.data === null) return
  const type = row.type as typeof types[number]
  const data = row.data as Record<string, unknown>
  const form = type === "form.created" ? data.form as Record<string, unknown> | undefined : undefined
  const session = form?.sessionID ?? data.sessionID
  if (!opaque(session)) return
  let sequence: number | null = null
  let request: string | null = null
  if (type.startsWith("session.execution.")) {
    const durable = row.durable as Record<string, unknown> | undefined
    if (durable?.aggregateID !== session || durable.version !== 1 ||
        !Number.isSafeInteger(durable.seq) || (durable.seq as number) < 0) return
    sequence = durable.seq as number
  } else {
    const id = type === "permission.replied" ? data.requestID : form?.id ?? data.id
    if (!opaque(id)) return
    request = id
  }
  return { schema_version: 1, stream, type, session, event: row.id, created: row.created, sequence, request }
}

function record(helper: string, input: unknown, signal: AbortSignal): Promise<boolean> {
  return new Promise(resolve => {
    const child = spawn(helper, ["phase-span", "--native-runtime-event"], {
      stdio: ["pipe", "ignore", "ignore"], signal, timeout: 20_000,
    })
    // A closed pipe or unavailable admission is not a reason to print private data.
    child.stdin.on("error", () => {})
    child.on("error", () => resolve(false))
    child.once("close", code => resolve(code === 0))
    child.stdin.end(JSON.stringify(input))
  })
}

export default Plugin.define({
  id: "dotfiles-ai.dbsctr-runtime-adapter",
  setup(ctx) {
    const { HOME, DOTFILES_AI_DBSCTR_RUNTIME_ADAPTER_ENABLED: enabled,
      DOTFILES_AI_DBSCTR_RUNTIME_ADAPTER_REGISTRATION: registration } = process.env
    if (enabled !== "1" || !HOME || !registration || !isAbsolute(HOME) || !isAbsolute(registration)) return
    const helper = join(HOME, ".local/bin/dbsctrctl")
    const controller = new AbortController()
    const streams = new Map<string, string>()
    void (async () => {
      for await (const event of ctx.event.subscribe({ types: [...types], signal: controller.signal })) {
        if (controller.signal.aborted) return
        const input = project(event, "")
        if (!input) {
          streams.clear() // A lost boundary cannot join a later terminal to an earlier start.
          continue
        }
        if (!streams.has(input.session) && streams.size >= 128) streams.clear()
        input.stream = streams.get(input.session) ?? randomUUID()
        streams.set(input.session, input.stream)
        if (!await record(helper, input, controller.signal)) streams.delete(input.session)
      }
    })().catch(() => {
      if (!controller.signal.aborted) console.warn("DBSCTR native runtime observation unavailable")
    })
    return () => controller.abort()
  },
})
