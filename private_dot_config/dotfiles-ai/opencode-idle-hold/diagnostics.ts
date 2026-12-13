// The presenter's only diagnostic line. Anything else is never logged verbatim.
const line = /^observation=(?:idle|busy|unknown) reason=(none|registration|peer|identity|deadline|response|location_changed|generation_changed|publication) elapsed_ms=(\d{1,9}) locations=(\d{1,4})$/
const slowMs = 7_500 // half the presenter's 15-second observation deadline

export type ObserverState = "ok" | "slow" | "unavailable"

/** Next observer state and the single message to log when it changes. */
export function nextObserverState(previous: ObserverState, failed: boolean, stderr: string): [ObserverState, string | undefined] {
  const match = String(stderr ?? "").trim().split("\n").at(-1)?.match(line)
  const fields = match ? `elapsed_ms=${match[2]}, locations=${match[3]}` : undefined
  const state: ObserverState = failed ? "unavailable" : match && Number(match[2]) > slowMs ? "slow" : "ok"
  if (state === previous) return [state, undefined]
  if (state === "unavailable") {
    return [state, `OpenCode idle hold unavailable (reason=${match?.[1] ?? "unreported"}${fields ? `, ${fields}` : ""})`]
  }
  if (state === "slow") return [state, `OpenCode idle observation slow (elapsed_ms=${match![2]} of 15000, locations=${match![3]})`]
  return [state, `OpenCode idle hold restored${fields ? ` (${fields})` : ""}`]
}
