# Source review and maintenance

The [source lock](sources.lock.json) binds three immutable Microsoft commits
to 31 canonical skill roots. It records each upstream and packaged SHA-256,
source and installed path, Git mode (all selected files are `100644`), and
the patch and its digest for each adapted repository. The 26 Fabric shared
pages are included once under [common/](common/). The three [MIT
licenses](licenses/) and Fabric CLI `NOTICE.txt` are retained verbatim. The CLI
notice describes third-party components of the CLI distribution; this
package carries its skill guidance and helpers, with no CLI binary.
Databricks keeps its existing [provenance and license
scope](../../dbsctr/references/python-data-sources/databricks/sources.lock.json).

## Execution and trust boundaries

- Review instructions as persistent input to the client. Every Microsoft
  entrypoint states the execution scope. Drafts and artifact reviews work
  offline. Apply workload request-attribution headers only to independently
  authorized Fabric calls. Do not print tokens, keys, or connection strings in
  review evidence.
- Shared links and stale cross-skill pointers resolve to the selected sibling
  trees. Upstream MCP setup links are optional external documentation. SQL
  Endpoint, Fabric IQ, and any additional MCP surfaces use separately
  configured native clients; select a fallback only when the workload and
  requested operation allow it. Azure CLI, `fab`, Databricks CLI, optional
  SDKs, runtimes, and credentials retain their own installer and access owners.
- Eventstream and the other authoring dispatchers scope terminal writes to
  authorized live authoring. `fab --version` checks the local CLI. The Fabric
  CLI health helper checks local availability by default and checks
  authentication plus one workspace only when given `--workspace`. It does
  not enumerate other workspaces.
- The selected helper trees are inert input during deployment. Dataflows
  examples process data locally for charts; deployment-pipeline and Plan
  utilities compare or assemble definitions. Eventhouse Shell/PowerShell
  recipes can read, ingest, change policy, or deploy definitions. Fabric CLI
  Power BI helpers inspect refresh history, trigger refresh, or rebind reports.
  Project Osmos helpers check capacity and routing, may open a task page, and
  can send task messages or upload files; their shared Python modules and
  PowerShell entrypoint remain within that skill. Synapse helpers can submit
  SQL or Spark work and use a sibling .NET project. These effects require the
  selected tool and separately authorized task, identity, target, data, and
  cost. Package tests use static or fake inputs; they do not run cloud recipes.
- Plugin bundles, APM package manifests, separate plugin agents, MCP
  registrations and installation hooks are outside the projection.

## Update and recovery

Compare all selected roots and shared pages against the new immutable commit,
including removed and renamed roots. Review upstream licenses, notices, changed
instructions, helper effects and transitive paths. Regenerate the provenance
entries and unified patches together. From a disposable copy of the skill
tree, apply each recorded patch in reverse with `patch --batch --fuzz=0 -R -p1`;
compare the result with the upstream hashes. Re-apply forward and verify
packaged bytes. Run the catalog, resource, routing and exact projection tests
before delivery. Use native discovery to confirm name availability after an
authorized apply.

For drift or partial installation, compare exact targets with the prior and
candidate inventories. Reconcile unowned collisions and independent edits
before previewing another apply. Retry the same bounded projection or restore
the previous matching version. Retire owned roots only after checking route
callers and live state. Distribution maintainers own updates and recovery;
report verification or provenance failures to them with the affected path and
commit, without including private workspace data.
