// Bun fixture: artificial stores, no transport. Test the installed package, not a copy of its logic.
import assert from "node:assert/strict"
import { chmodSync, linkSync, mkdirSync, readFileSync, renameSync, symlinkSync, unlinkSync, writeFileSync } from "node:fs"
import { join } from "node:path"

const home = process.cwd()
assert.equal(home, process.env.HOME)
const pkg = join(home, ".config/dotfiles-ai/opencode-vertex")
const binding = JSON.parse(readFileSync(join(pkg, "binding.json"), "utf8"))
const adc = join(home, ".config/gcloud-vertex/application_default_credentials.json")
const work = join(home, ".config/gcloud/application_default_credentials.json")
assert.equal(binding.credentials, adc)
const input = {
  type: "authorized_user", client_id: "fixture-client", client_secret: "fixture-secret",
  refresh_token: "first", quota_project_id: "fixture-ai", account: "fixture@example.com",
  rapt_token: "fixture-proof", universe_domain: "googleapis.com",
}
const scope = "https://www.googleapis.com/auth/cloud-platform"
const endpoint = "https://oauth2.googleapis.com/token"
const base = "https://aiplatform.googleapis.com/v1beta1/projects/fixture-ai/locations/global/publishers/google/models/"
const gemini = "gemini-3.5-flash"
const url = base + gemini + ":streamGenerateContent?alt=sse"
const marker = "Bearer dotfiles-ai.isolated-vertex.v1"
const success = {token_type:"Bearer", expires_in:3500, access_token:"fixture-only", scope}
const response = (body: unknown, status = 200) => Response.json(body, {status})
let calls = 0
let reply = async (_signal: AbortSignal) => response(success)
let sent: URLSearchParams
globalThis.fetch = (async (destination: string, options: RequestInit) => {
  calls++
  assert.equal(destination, endpoint)
  assert.equal(options.method, "POST")
  assert.equal(options.redirect, "error")
  assert.ok(options.signal instanceof AbortSignal)
  sent = new URLSearchParams(String(options.body))
  return reply(options.signal)
}) as typeof fetch

const {authorize} = await import(join(pkg, "vertex.ts"))
function event(target = url, headers = {}, method = "POST", signal?: AbortSignal) {
  return {
    model: {providerID:"google-vertex", id:gemini},
    request: new Request(target, {method, signal, headers: {
      authorization:marker, "content-type":"application/json", ...headers,
    }}),
  }
}
function replace(value: unknown = input) {
  writeFileSync(adc + ".next", typeof value === "string" ? value : JSON.stringify(value), {mode:0o600})
  renameSync(adc + ".next", adc)
}
async function refused(e: ReturnType<typeof event>, category: string, exchanges = 0) {
  const before = calls
  const original = e.request
  await assert.rejects(authorize(e), {message:`Vertex: ${category}`})
  assert.equal(e.request, original)
  assert.equal(calls - before, exchanges)
}
mkdirSync(join(home, ".config/gcloud"))
mkdirSync(join(home, ".config/gcloud-vertex"))
const ordinary = JSON.stringify({...input, refresh_token:"ordinary"})
writeFileSync(work, ordinary, {mode:0o600})
await refused(event(), "credential unavailable")
replace()
if (process.env.GOOGLE_VERTEX_PROJECT) {
  // Even a matching request URL cannot make a stale machine binding usable.
  delete process.env.GOOGLE_VERTEX_LOCATION
  await refused(event(), "route refused")
  process.env.GOOGLE_VERTEX_LOCATION = "global"
  process.env.GOOGLE_VERTEX_PROJECT = "changed-ai"
  await refused(event(), "route refused")
  process.env.GOOGLE_VERTEX_PROJECT = "fixture-ai"
}
for (const target of [
  url.replace("https:", "http:"), url.replace(".com/", ".com:8443/"), url.replace(".com/", ".com.example/"),
  url.replace("//", "//user@"), url.replace("global", "us-central1"), url.replace("fixture-ai", "other"),
  url.replace("/google/", "/anthropic/"), url.replace(gemini, "gemini-wrong"), url.replace(gemini, "gemini-%2f"),
  url.replace(":streamGenerateContent", ":predict"), url + "&alt=json", url + "#fragment",
]) await refused(event(target), "route refused")
for (const headers of [
  {authorization:"Bearer ordinary"}, {"x-goog-api-key":"fixture"}, {host:"other.invalid"},
  {"x-goog-request-params":"project=other"}, {"x-http-method-override":"GET"},
]) await refused(event(url, headers), "route refused")
await refused(event(url, {}, "GET"), "route refused")
await refused({...event(), model:{id:gemini, providerID:"other"}}, "route refused")

// A normal JSON parse silently drops the escaped duplicate in favor of input.type.
const duplicateType = String.raw`{"t\u0079pe":"other",${JSON.stringify(input).slice(1)}`
assert.deepEqual(JSON.parse(duplicateType), input)
for (const data of [
  "{", null, [], " ".repeat(65537), duplicateType,
  ...[{type:"service_account"}, {client_id:""}, {client_secret:0}, {refresh_token:""},
    {quota_project_id:"fixture-work"}, {account:"other@example.com"}, {universe_domain:"other.invalid"},
    {token_uri:"https://other.invalid/token"}, {rapt_token:42},
    {service_account_impersonation_url:"https://example.invalid/"}].map(o => ({...input, ...o})),
]) {
  replace(data)
  await refused(event(), "credential unavailable")
}
replace()
chmodSync(adc, 0o644)
await refused(event(), "credential unavailable")
unlinkSync(adc)
symlinkSync(work, adc)
await refused(event(), "credential unavailable")
unlinkSync(adc)
linkSync(work, adc)
await refused(event(), "credential unavailable")
replace()
for (const name of ["GOOGLE_APPLICATION_CREDENTIALS", "CLOUDSDK_AUTH_CREDENTIAL_FILE_OVERRIDE"]) {
  process.env[name] = adc
  await refused(event(), "credential unavailable")
  delete process.env[name]
}
process.env.CLOUDSDK_CONFIG = join(home, ".config/gcloud-vertex")
await refused(event(), "credential unavailable")
delete process.env.CLOUDSDK_CONFIG
const first = event(url, {"x-goog-user-project":"fixture-work"})
await authorize(first)
assert.deepEqual(Object.fromEntries(sent!), {
  grant_type:"refresh_token", client_id:input.client_id, client_secret:input.client_secret,
  refresh_token:"first", rapt:"fixture-proof", scope,
})
assert.equal(first.request.headers.get("authorization"), "Bearer fixture-only")
assert.equal(first.request.headers.get("x-goog-user-project"), "fixture-ai")
assert.equal(first.request.redirect, "error")
await refused(first, "route refused")

// OpenCode adds both parent-session headers when dispatching a subagent.
const parentHeaders = {
  "x-opencode-parent-session-id": "ses_fixture_parent",
  "x-parent-session-id": "ses_fixture_parent",
}
const child = event(url, parentHeaders)
await authorize(child)
for (const [name, value] of Object.entries(parentHeaders)) {
  assert.equal(child.request.headers.get(name), value)
}
assert.equal(child.request.headers.get("authorization"), "Bearer fixture-only")
await refused(event(url, {...parentHeaders, "x-goog-request-params":"project=other"}), "route refused")

replace({...input, refresh_token:"second", account:"", rapt_token:undefined, token_uri:endpoint})
await authorize(event())
assert.equal(sent!.get("refresh_token"), "second")
assert.equal(sent!.has("rapt"), false)
assert.equal(process.env.GOOGLE_CLOUD_PROJECT, "fixture-work")
assert.equal(readFileSync(work, "utf8"), ordinary)

reply = async () => response({...success, scope:`openid ${scope} email`})
await authorize(event())
reply = async () => response({...success, scope:`openid ${scope}.read-only`})
await refused(event(), "temporarily unavailable", 1)
reply = async () => { writeFileSync(adc, JSON.stringify(input)); return response(success) }
await refused(event(), "credential unavailable", 1)
reply = async () => { replace(); return response(success) }
await refused(event(), "credential unavailable", 1) // identical replacement still retires the in-flight file
const changed = event()
reply = async () => { changed.request.headers.set("host", "other.invalid"); return response(success) }
await refused(changed, "route refused", 1)
reply = async () => response({error:"invalid_grant", error_description:"private response"}, 400)
await refused(event(), "sign-in required", 1)
reply = async () => { throw new Error("private error") }
await refused(event(), "temporarily unavailable", 1)
for (const bad of [
  () => Response.redirect("https://other.invalid/"), () => response(success, 503), () => new Response("{"),
  () => response({...success, access_token:"bad\nvalue"}), () => response({...success, expires_in:0}),
  () => response({...success, refresh_token:"rotated"}), () => response({...success, token_type:"other"}),
  () => response({...success, scope:"openid"}), () => response({...success, padding:"x".repeat(65536)}),
]) {
  reply = async () => bad()
  await refused(event(), "temporarily unavailable", 1)
}
const cancelled = new AbortController()
reply = async signal => {
  cancelled.abort()
  assert.ok(signal.aborted)
  return response(success)
}
await refused(event(url, {}, "POST", cancelled.signal), "temporarily unavailable", 1)
await refused(event(url, {}, "POST", cancelled.signal), "temporarily unavailable")
const timeout = AbortSignal.timeout
let duration = 0
AbortSignal.timeout = ms => { duration = ms; return timeout(10) }
reply = signal => new Promise((_, reject) => signal.addEventListener("abort", () => reject(new Error("timeout"))))
const keepAlive = setTimeout(() => process.exit(2), 2000)
await refused(event(), "temporarily unavailable", 1)
clearTimeout(keepAlive)
assert.ok(duration > 0 && duration <= 30000)
console.log("isolated Vertex requests passed")
