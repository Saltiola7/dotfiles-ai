# OpenCode Vertex credential isolation

## Problem and scope

A developer can have working default Google Application Default Credentials
(ADC) and a separate Vertex login. Setting a project does not select an
identity. The [V2 provider](https://opencode.ai/docs/providers#vertex) uses
`google-vertex`. In 2.5.0 the legacy `googleAuthOptions.keyFilename` setting
does not bind that provider's Google Auth client. A missing-credential error
alone cannot distinguish missing input from a failed refresh or identify the
store used. A new conversation may reuse the same server.

The first delivery covers the Linux workstation (`linux_workstation.enabled`,
excluding remote users and headless servers). The separate
[RHEL source delivery](rhel-target.md#opencode-int-086-int-094-int-107)
shares the request contract below, with its own input and migration rules.
Keep the existing local
`opencode.vertex_project`, `vertex_location`, `vertex_credentials` and optional
`vertex_account` inputs and empty public defaults. Use the same isolated ADC
as [`vertex-reauth`](../README.md#isolated-vertex-reauthentication).
Login, identity verification, credential replacement and quota repair stay
with their existing owners. This adapter only obtains a short-lived access
token on demand. No login prompts, scheduler, global exports, ADC writes,
fallback provider, new package manager, model change or service restart.
Other platforms and Cline retain their existing behavior.

## Request contract

1. With a configured Vertex project, render the canonical V2
   `providers.google-vertex.settings` project and location, HTTP transport,
   an inert `accessToken` marker and one local [server plugin](https://opencode.ai/docs/build/plugins/server).
   The marker contains no credentials. It prevents native default credential
   discovery before the hook runs. A missing hook must never authenticate via
   ambient credentials. Retain native catalog entries and agent affinity.
2. Scope `http.request` to `google-vertex`, including auxiliary session calls.
   Validate the marker, method and complete destination **before** acquisition.
   Trust the owner-controlled rendered binding, never a workspace-selected
   file, URL, project or credential. Accept only HTTPS POST to the exact global
   `aiplatform.googleapis.com` or corresponding regional `LOCATION-aiplatform.googleapis.com`
   with the configured project and location, expected publisher, safe model
   segment and native operation. Qualify Gemini generation and the existing
   Vertex Claude message route. Reject unexpected overrides, credentials in
   the URL, ports, query parameters, headers or paths that change routing.
   Keep legitimate native stream selectors. Refuse redirects.
3. For each request read the current bounded, owner-only regular file at
   the isolated absolute `application_default_credentials.json` path. Reject
   links, default-store aliases, unsafe ownership or replacement during use.
   Accept only an unambiguous `authorized_user` with complete refresh fields,
   expected quota project and standard Google universe and token endpoint.
   Reject conflicting account metadata when bound. An account field can be
   absent or empty; file metadata cannot prove the authenticated principal.
   Never substitute the ordinary file, SDK profile, metadata service or an
   old access token when validation fails.
4. Exchange the refresh credential only with `https://oauth2.googleapis.com/token`
   for cloud-platform access. Preserve a supplied reauthentication proof;
   an offline SDK 595.0.0 fixture showed its token-printing conversion can
   omit one. Require verified TLS, no redirects, bounded input and response,
   cancellation and a finite deadline. No interactive challenge, retry or
   token persistence. Reject malformed responses, failed refresh, unhandled
   rotation or a changed source before attaching the bearer. Recheck the
   destination and replace the marker and quota header in the one outgoing
   request. No adapter replay, including after provider rejection.
5. Return a short fixed failure category distinguishing routing, unavailable
   credential, sign-in required and transient failure. Exclude raw errors,
   bodies, tokens, account, paths and project identifiers. No secret in
   configuration, argv, environment, plugin storage, history or logs. The
   server and installed plugins run as the same trusted user; HTTP hooks
   later in the chain see modified headers. Review that chain before any
   activation. This is routing isolation, not isolation from hostile code
   running as that user.

## Migration and recovery

Use the existing chezmoi modifier. On the workstation recognize the old managed
`provider.google-vertex-anthropic` entry and the new owned declaration.
Replace only managed values, keep unrelated provider and plugin settings,
order, exclusions, permissions, local fields and history. Refuse ambiguous
or conflicting ownership before overwriting the target. Reapplying a
generation is idempotent. An enabled project with a missing credential must
fail closed. Without a configured project, omit the managed route and remove
only an identified prior managed registration. Do not disable independent
user configuration or delete a credential.

For a later approved activation, preview the precise package and config
targets. Preserve private preimages, install the adapter before switching
configuration and verify the resolved route in a fresh process. Activation
of an existing shared service is a separate operation. On failure withdraw
the route from use, restore the matched config and package preimages, verify
unrelated state and keep Vertex unused until requalified. Retire only owned
files after withdrawing their registration. Recheck on provider, plugin
API, authentication format, transport or configuration merge changes.

## Qualification

Use project `pytest` and rendered chezmoi output. Use the supported Bun
runtime and an explicitly selected OpenCode V2 binary in a disposable,
network-isolated Linux environment. Record the exact binary and versions.
No live home, provider traffic, login, inference or real model responses.
Intercept the request before transport, with invented credentials and
synthetic token replies. Never add a production endpoint override for tests.

| Given | When | Required evidence |
|---|---|---|
| A new or legacy home for each selected target | Render, apply twice, change the binding, disable and reverse | One managed route when enabled; no duplicate plugin, unrelated loss, changed permissions or secret in output. Conflicts preserve the target. Other profiles retain their rendering. |
| Distinct usable default and isolated stores | Submit a synthetic Gemini request | Only the isolated exchange occurs. Verify exact destination, scope, optional proof, bearer, quota and redirect policy. Confirm existing managed Vertex Claude routing offline. |
| The server and session remain open | Replace the isolated file and submit the next request in retained and fresh sessions | Both see the new credential immediately. Replacement during exchange prevents stale dispatch. |
| Valid default ADC, missing or malformed isolated ADC, wrong quota, rejection, timeout, cancellation or unsafe destination | Attempt the controlled request | No default lookup, stale reuse, credential disclosure, interactive effect or replay. Invalid destinations cause no exchange. An absent adapter cannot use default ADC. |
| An ordinary Google environment, with and without an explicit credential override | Launch a tool child, native shell and MCP from the same server | Each resolves the ordinary store and project; no isolated override, bearer or changed global state. |

The public-tree assertion, independent exact-change review and hosted CI
complement this offline proof. It cannot establish real account access or
entitlement to a model.

## Visual Evidence

Boundary, data/trust, interaction and dependency/deployment: required,
ordered route table below. State: not_applicable, no persistent session
credential state. Schema: not_applicable, existing settings and ADC formats.
Quantitative: not_applicable, correctness depends on routing invariants.

**Which process receives each credential when the shared server is retained?**

| Order | From → to | Permitted crossing |
|---|---|---|
| Setup | Distribution → server | Local package, binding and inert marker |
| Each call | Vertex session → scoped hook | Native request to validate |
| After validation | Isolated file → hook → Google token endpoint | Current user refresh material, never the model prompt |
| After recheck | Hook → native Vertex request | Short-lived bearer and quota project, no refresh material |
| Independently | Server → ordinary children | Original environment, no adapter credential |

**Text Equivalent:** The distribution loads the adapter and marker in the
server. Each Vertex request is checked before the hook reads the current
isolated credential. Only the token endpoint receives refresh material.
Only a rechecked Vertex request receives the bearer and quota. Children
inherit the original environment. Source: Request contract above. Owner:
distribution maintainers; update on any routing, ordering or trust change.
