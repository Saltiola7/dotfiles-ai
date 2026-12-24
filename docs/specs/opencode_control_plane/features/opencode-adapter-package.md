# OpenCode runtime adapter package manifest

`OPENCODE-ADAPTER-PKG-001` · OpenCode control plane · elevated risk · ready after `DBSCTRCTL-FAST-IMPORT-001`.
Use the [OpenCode Control Plane Engineering Profile](../PROFILE.md) and
[native runtime attribution contract](native-cycle-runtime-attribution.md).

## Scope and boundaries

| Boundary | Candidate contract |
|---|---|
| Managed `package.json` | Add `private_dot_config/dotfiles-ai/opencode-runtime-adapter/package.json` declaring `"name": "dotfiles-ai-opencode-runtime-adapter"`, `"type": "module"`, and `"exports": "./index.ts"`, matching `private_dot_config/dotfiles-ai/opencode-idle-hold/package.json`. |
| Routing and service neutrality | Preserve `INT-103` agent, model, provider, and permission defaults. Do not modify `opencode.json` plugin lists automatically or restart `opencode-shared.service` during source delivery or while active sessions run. |

## Acceptance

- Verify Bun/OpenCode directory-import resolution against `private_dot_config/dotfiles-ai/opencode-runtime-adapter`,
  chezmoi rendering of `~/.config/dotfiles-ai/opencode-runtime-adapter/package.json`,
  and publication/privacy checks. Live service reload and phase-telemetry
  qualification remain separately approved host operations.

## Visual Evidence

| Concern | Plan |
|---|---|
| Boundary and dependency/deployment | Covered by the scope table above (managed chezmoi source directory -> `~/.config/dotfiles-ai/opencode-runtime-adapter/{package.json,index.ts}`). |
| Interaction, state, data/trust, schema, and quantitative | Not applicable: event schema, privacy filtering, and performance claims are unchanged from `OPENCODE-RUNTIME-ADAPTER-001`. |

**Text Equivalent.** Adding the ESM `package.json` manifest makes the deployed
runtime-adapter directory resolvable as a package entrypoint without altering
event projection, permissions, or running services. OpenCode control plane owns
updates to this manifest.
