import { closeSync, constants, fstatSync, lstatSync, openSync, readSync, realpathSync } from "node:fs"
import { homedir } from "node:os"
import { basename, isAbsolute, join } from "node:path"
import binding from "./binding.json"

const endpoint = "https://oauth2.googleapis.com/token"
const scope = "https://www.googleapis.com/auth/cloud-platform"
const limit = 64 * 1024
const { project, location, account, credentials } = binding
const headers = new Set([
  "authorization", "content-length", "content-type", "user-agent", "x-goog-user-project",
  "x-opencode-client", "x-opencode-project", "x-opencode-session", "x-opencode-session-id",
  "x-opencode-parent-session-id", "x-parent-session-id", "x-session-affinity", "x-session-id",
])

type Dispatch = { model: { providerID: string; id: string }; request: Request }

// Match the complete native request, including its model, before reading any ADC.
function routed({ model, request }: Dispatch) {
  if (model.providerID !== "google-vertex" || typeof model.id !== "string" || request.method !== "POST" ||
      request.headers.get("authorization") !== "Bearer dotfiles-ai.isolated-vertex.v1" ||
      request.headers.get("content-type") !== "application/json" ||
      typeof project !== "string" || typeof location !== "string" ||
      !/^(?:[a-z][a-z0-9-]{4,28}[a-z0-9]|[1-9]\d{5,19})$/.test(project) ||
      !/^(?:global|[a-z]+-[a-z]+[0-9]+)$/.test(location)) return false
  // RHEL: a workspace literal can mask a missing or changed user-manager value.
  if (("projectFromEnv" in binding &&
       (process.env.GOOGLE_VERTEX_PROJECT || "") !== (binding.projectFromEnv ? project : "")) ||
      ("locationFromEnv" in binding &&
       (process.env.GOOGLE_VERTEX_LOCATION || "") !== (binding.locationFromEnv ? location : ""))) return false
  const claude = /^claude-[a-z0-9.-]+(?:@[a-z0-9-]+)?$/.test(model.id)
  if (!claude && !/^gemini-[a-z0-9.-]+$/.test(model.id)) return false
  for (const name of request.headers.keys()) {
    if (claude && (name === "anthropic-version" || name === "anthropic-beta")) continue
    if (!headers.has(name)) return false
  }
  const region = location === "global" ? "" : `${location}-`
  const root = `https://${region}aiplatform.googleapis.com/${claude ? "v1" : "v1beta1"}`
  const operation = claude ? `anthropic/models/${model.id}:streamRawPredict`
    : `google/models/${model.id}:streamGenerateContent?alt=sse`
  return request.url === `${root}/projects/${project}/locations/${location}/publishers/${operation}`
}

// Both supported wire formats are flat JSON objects. Count member names before
// accepting JSON.parse's last-value semantics, including escaped duplicate keys.
function fields(bytes: Uint8Array): Record<string, unknown> {
  const raw = new TextDecoder("utf-8", { fatal: true }).decode(bytes)
  const object = JSON.parse(raw)
  if (!object || typeof object !== "object" || Array.isArray(object) ||
      Object.values(object).some(value => value !== null && typeof value === "object")) throw new Error()
  let count = 0
  for (const match of raw.matchAll(/"(?:[^"\\]|\\.)*"\s*(:)?/g)) if (match[1]) count++
  if (count !== Object.keys(object).length) throw new Error()
  return object
}

function present(value: unknown): value is string {
  return typeof value === "string" && value.length > 0 && !/[\s\p{Cc}]/u.test(value)
}

function ordinary(path: string | undefined) {
  if (!path) return false
  try {
    return realpathSync(path) === credentials
  } catch (error) {
    if ((error as NodeJS.ErrnoException).code !== "ENOENT") throw error
    return false
  }
}

function currentFile() {
  const file = "application_default_credentials.json"
  if (!isAbsolute(credentials) || basename(credentials) !== file || realpathSync(credentials) !== credentials ||
      ordinary(join(homedir(), ".config/gcloud", file)) || ordinary(process.env.GOOGLE_APPLICATION_CREDENTIALS) ||
      ordinary(process.env.CLOUDSDK_AUTH_CREDENTIAL_FILE_OVERRIDE) ||
      (process.env.CLOUDSDK_CONFIG && ordinary(join(process.env.CLOUDSDK_CONFIG, file)))) throw new Error()
  const stat = lstatSync(credentials, { bigint: true })
  if (!stat.isFile() || stat.uid !== BigInt(process.getuid!()) || stat.nlink !== 1n ||
      (stat.mode & 0o7177n) !== 0n || (stat.mode & 0o400n) === 0n ||
      stat.size <= 0n || stat.size > BigInt(limit)) throw new Error()
  return stat
}

function snapshot() {
  const original = currentFile()
  function verify(stat = currentFile()) {
    if (stat.dev !== original.dev || stat.ino !== original.ino || stat.size !== original.size ||
        stat.ctimeNs !== original.ctimeNs || stat.mtimeNs !== original.mtimeNs) throw new Error()
  }
  const fd = openSync(credentials, constants.O_RDONLY | constants.O_NOFOLLOW | constants.O_NONBLOCK)
  try {
    verify(fstatSync(fd, { bigint: true }))
    const bytes = Buffer.alloc(Number(original.size))
    if (readSync(fd, bytes) !== bytes.length) throw new Error()
    verify()
    const adc = fields(bytes)
    if (adc.type !== "authorized_user" || adc.quota_project_id !== project || typeof account !== "string" ||
        "service_account_impersonation_url" in adc || "credential_source" in adc ||
        !present(adc.client_id) || !present(adc.client_secret) || !present(adc.refresh_token) ||
        ("account" in adc && (typeof adc.account !== "string" ||
          (account && adc.account && adc.account.toLowerCase() !== account.toLowerCase()))) ||
        ("universe_domain" in adc && adc.universe_domain !== "googleapis.com") ||
        ("token_uri" in adc && adc.token_uri !== endpoint) ||
        ("rapt_token" in adc && !present(adc.rapt_token))) throw new Error()
    const form = new URLSearchParams({
      grant_type: "refresh_token", client_id: adc.client_id, client_secret: adc.client_secret,
      refresh_token: adc.refresh_token, scope,
    })
    if (present(adc.rapt_token)) form.set("rapt", adc.rapt_token)
    return { form, verify }
  } finally {
    closeSync(fd)
  }
}

async function readReply(response: Response) {
  const reader = response.body?.getReader()
  if (!reader || response.redirected || (response.url && response.url !== endpoint)) throw new Error()
  const bytes = new Uint8Array(limit)
  let used = 0
  try {
    for (;;) {
      const { done, value } = await reader.read()
      if (done) return fields(bytes.subarray(0, used))
      if (value.length > limit - used) throw new Error()
      bytes.set(value, used)
      used += value.length
    }
  } finally {
    void reader.cancel().catch(() => {})
  }
}

async function exchange(form: URLSearchParams, signal: AbortSignal) {
  const response = await fetch(endpoint, {
    method: "POST", body: form, redirect: "error", credentials: "omit", cache: "no-store",
    tls: { rejectUnauthorized: true }, signal,
  })
  const data = await readReply(response)
  if ((response.status === 400 && data.error === "invalid_grant") || response.status === 401) return null
  if (response.status !== 200 || "error" in data || data.token_type !== "Bearer" ||
      !present(data.access_token) || !/^[a-zA-Z0-9._~+/-]+=*$/.test(data.access_token) ||
      typeof data.expires_in !== "number" || !Number.isSafeInteger(data.expires_in) || data.expires_in <= 0 ||
      ("scope" in data && (typeof data.scope !== "string" ||
        !data.scope.split(" ").some(granted => granted === scope))) ||
      ("refresh_token" in data && data.refresh_token !== form.get("refresh_token")) ||
      ("rapt_token" in data && data.rapt_token !== form.get("rapt"))) throw new Error()
  return data.access_token
}

export async function authorize(event: Dispatch) {
  // Fail with a fixed category only. Never forward a filesystem or provider error.
  let reason = "route refused"
  try {
    const { request } = event
    if (!routed(event)) throw new Error()
    reason = "temporarily unavailable"
    const signal = AbortSignal.any([request.signal, AbortSignal.timeout(10_000)])
    signal.throwIfAborted()
    reason = "credential unavailable"
    const source = snapshot()
    reason = "temporarily unavailable"
    signal.throwIfAborted()
    const token = await exchange(source.form, signal)
    signal.throwIfAborted()
    reason = "credential unavailable"
    source.verify()
    if (!token) {
      reason = "sign-in required"
      throw new Error()
    }
    reason = "route refused"
    if (event.request !== request || !routed(event)) throw new Error()
    const authorized = new Request(request, { redirect: "error" })
    authorized.headers.set("authorization", `Bearer ${token}`)
    authorized.headers.set("x-goog-user-project", project)
    event.request = authorized
  } catch {
    throw new Error(`Vertex: ${reason}`)
  }
}
