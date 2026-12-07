# Data platform toolkit

`data-platform-toolkit` helps a developer choose the right Microsoft Fabric,
Kusto or Databricks skill for the task at hand. A developer can also invoke any
specialist directly by its upstream name. The toolkit is one router; the
specialists own the instructions for their respective products.

Owner: dotfiles-ai distribution maintainers. The existing [Engineering
Profile](../PROFILE.md), [Product Intent](../PRODUCT.md) and [skill activation
policy](global-agent-instructions.md) apply. The change affects the shared
OpenCode and Codex CLI/Desktop skill catalog. Risk is **elevated** because it
distributes persistent third-party instructions and helpers. Python applies to
validation and packaged scripts; Security applies to source integrity and
external access. The distribution deploys files, not cloud resources.

## Catalog and ownership

Ship **32 new names**: the locally authored router and 31 Microsoft specialists.
Use the canonical skill trees below, not the generated copies in plugins.
The folder name and `name` in `SKILL.md` agree at all three pins.

| Pinned Microsoft source | Selected roots |
|---|---|
| [Skills for Fabric v0.3.24](https://github.com/microsoft/skills-for-fabric/tree/648d30851e7463701f879d700c2783d820deabba/skills) | All 28 roots in `skills/`, listed below; take each once, including those also shipped in the Power BI plugin. |
| [Fabric CLI](https://github.com/microsoft/fabric-cli/tree/2c58d3519b7b828a01ead3e4273fb530177f6df6/.ai-assets/skills) | `fabric-cli-core`, `fabric-cli-powerbi`: guidance for the native `fab` executable. |
| [KQL](https://github.com/microsoft/skills/tree/47eb3888eb42aef074fcb617931bf6e5934e45d9/.github/skills/kql) | `kql`: Kusto Query Language syntax, query writing and review, including work from a supplied schema. |

| Fabric workload | Upstream names |
|---|---|
| Events and real-time analytics | `eventhouse-cli`, `eventstream-cli`, `eventschemaset-cli`, `activator-cli` |
| Engineering, SQL and data integration | `spark-cli`, `sqldw-cli`, `sqldb-cli`, `dataflows-cli`, `e2e-medallion-architecture`, `project-osmos` |
| Discovery, operations, governance and cost | `search-consumption-cli`, `onelake-catalog-cli`, `databasehub-cli`, `fabric-policies-cli`, `azmon-mirroredcatalogs-operations-cli`, `e2e-fabric-cost-estimation` |
| Source control, promotion and configuration | `git-integration-operations-cli`, `deployment-pipelines-authoring-cli`, `variable-library-cli` |
| Power BI, Fabric IQ and planning | `semantic-model-authoring`, `powerbi-report-cli`, `fabriciq`, `ontology-cli`, `plan-cli` |
| Migrations into Fabric | `databricks-migration`, `synapse-migration`, `hdinsight-migration`, `pipeline-migration` |

The eight existing Databricks specialists stay under the distribution's
[Databricks routing table](../../../../dot_agents/skills/dbsctr/references/database-specialists.md)
and [source lock](../../../../dot_agents/skills/dbsctr/references/python-data-sources/databricks/sources.lock.json).
Reference those routes directly. Do not copy or relicense their contents as
generic Spark guidance. Microsoft's `databricks-migration` is a Fabric skill;
membership is determined by source and task, not the `databricks-` prefix.

## Selection and behavior

Identify the platform, the artifact or language, and what the developer wants
to do. Descriptions, examples and routing fixtures must make sense in any
repository, using public product concepts and synthetic data where needed.
Recommend the smallest matching set. A direct request for a specialist
needs no round trip through the router. Outside active DBSCTR the existing
suggest-and-wait rule applies; inside DBSCTR, its Data guidance can point to
the Fabric routes without duplicating the table or routing back to itself.

| Given | When the developer asks for… | Expected route and result |
|---|---|---|
| Supplied event schema and query | Fix a five-minute KQL aggregation | `kql`; explain or return the query offline. |
| A Fabric stream and a KQL database | Aggregate before events land, or persist an aggregation after ingestion | `eventstream-cli` for the stream operator; `eventhouse-cli` for a database materialized view. For an end-to-end request, use each at its boundary. |
| A Lakehouse SQL endpoint or a Databricks SQL warehouse | Diagnose the same SQL symptom | `sqldw-cli` for Fabric T-SQL; `databricks-dbsql` for Databricks SQL. Use project evidence or ask which engine if the answer would change. |
| An existing Databricks pipeline | Repair a Lakeflow definition, or migrate it into Fabric | `databricks-pipelines` for the repair; `databricks-migration` for the explicit migration. Fabric Spark notebook work selects `spark-cli`. |
| A Power BI model or report | Use `fab` commands, author a model, edit a report definition, or query a model through Fabric IQ | Select `fabric-cli-powerbi`, `semantic-model-authoring`, `powerbi-report-cli`, or `fabriciq` respectively. Report a missing Fabric IQ MCP connection only for the live query. |
| A Fabric workspace | List items using `fab`, or draft a workload-specific REST request | `fabric-cli-core` for `fab`; the named workload for its REST recipe, often `az rest`. Check the requested tool only if execution is needed. |
| An unspecified pipeline, plan, or Spark file | Review it with no evidence of either platform | Use ordinary project guidance. `plan-cli` handles a Fabric Plan item; `deployment-pipelines-authoring-cli` handles promotion between Fabric environments. Neither is a generic pipeline router. |

Drafting, explaining and reviewing work from supplied artifacts must succeed
without login, network calls or a workspace. A request to inspect is not
authority to create a resource to make inspection succeed. For live work,
respect the selected tool, workspace, identity, cost and allowed operation.
If a capability is absent, name the missing prerequisite and return the useful
static result. Do not install a CLI, register an MCP server, list unrelated
workspaces, switch identity, or execute a write as a fallback.

## Packaging, updates and recovery

- Put the router in `dot_agents/skills/data-platform-toolkit/SKILL.md`; keep the
  decision table in `references/routing.md`, the source review in
  `references/review.md`, and Microsoft provenance in `references/sources.lock.json`.
  Put each Microsoft skill in its own sibling directory under its original name.
  No aliases, per-skill wrappers, new package manager or global activation rule.
- Retain each selected root's resources. Package the Fabric collection's
  required `common/` material once under the router's `references/`, including
  transitive dependencies. Adjust links, code-path references and helper lookups
  for the installed layout. Direct specialist use must resolve the same files
  without loading the router first. Document optional external services as such.
- Record each source commit, subtree, original file hashes/modes, packaged
  hashes/modes, and any reversible adaptations or exclusions. Retain the three
  MIT licenses and applicable notices, including review of the CLI repository's
  `NOTICE.txt`. Preserve the separate Databricks license and ownership. Review
  instruction and helper effects even when a file is byte-identical to upstream.
- Qualify upstream imperatives at their point of use, including when invoked
  directly: Eventstream's “terminal write” applies only to authorized authoring;
  the `fab` health check tests live connectivity. Neither belongs in a static
  review or an installation check. Account for upstream request-attribution
  headers on authorized Fabric calls; they do not justify sending a request.
  Marketplace manifests, plugin agents, MCP registrations and install hooks
  are outside the shared skill package.
- On updates, compare the full selected trees with the previous pin. Review
  new, removed and renamed roots, license changes, helpers and shared resources
  before changing routes and lock together. On a failed or partial apply,
  compare the exact targets with the previous and candidate inventories. Retry
  the scoped apply or restore the prior matched set, preserving independent
  edits. Retire an owned root only after reviewing its callers and live state.

## Visual Evidence

| Concern | Evidence decision |
|---|---|
| Boundary | required: owner column in the transitions below |
| Interaction | required: ordered delivery steps below |
| State | required: source, installed, discovered and runtime observations below |
| Data/trust | required: transitions from vendor to distribution and from selected guidance to authorized use below |
| Schema | not_applicable: the toolkit reuses the distribution's file inventory model; it owns no platform data schema |
| Dependency/deployment | required: catalog projection and dependencies below |
| Quantitative | not_applicable: the catalog is an enumerated set; there is no performance or quality comparison |

| Transition | Owner and evidence |
|---|---|
| Vendor source → managed skill files | Maintainer reviews the immutable roots, license notices and shared dependencies; lock and patches account for their contents. |
| Managed files → isolated shared catalog | Chezmoi projects exact targets with install scripts excluded. Verify the full file set, bytes, modes and links; a second apply yields an empty diff. |
| Isolated result → installed catalog | Maintainer checks same-name entries and previews exact targets under `~/.agents/skills/`. Unowned collisions or changed live bytes stop replacement pending reconciliation. Preserve unrelated files. |
| Installed files → discoverable names | The native client lists each intended name once. A filesystem check alone cannot prove discovery; a catalog listing alone cannot prove routing behavior. |
| Selected skill → platform operation | Only a separately authorized task uses the selected live runtime. A missing CLI, MCP connection or workspace permission leaves offline guidance usable. |

**Text Equivalent:** Microsoft supplies the pinned guidance. The distribution
reviews and packages it with its dependencies; chezmoi reproduces those files
before a maintainer applies them to the shared catalog. Each client establishes
its own discovery result. Executing a platform request requires independent
authority and capability. This feature and the source lock own these transitions;
update them together when a source, destination, owner or prerequisite changes.

## Validation and Build handoff

1. Verify the 28 + 2 + 1 upstream identities and the single local router.
   Use the original skill-creator validator for the 32 new entrypoints.
   Check pin and license provenance, reconstruct adapted files, and resolve
   Markdown, bundled templates, script/data lookups and cross-root dependencies
   in a clean install. A missing `common/` page or name collision must be visible.
2. Use ordinary workload requests from the behavior table as offline routing
   fixtures. Cover direct invocation, incidental mentions, a mixed-platform
   request, unavailable runtime, and a read-only request against an authoring
   recipe. Exercise coverage of every named route. Keep fixture results distinct
   from observed native selection or actual platform execution.
3. Follow [the existing projection tests](../../../../tests/test_python_data_specialists.py):
   apply only the new roots and changed routing reference into a disposable
   destination with existing Databricks guidance and an unmanaged sentinel.
   Check exact contents, modes, no side effects, an empty repeated diff, and
   unchanged Databricks bundles. Run the affected pytest suite and the
   [public-tree check](../../../../tests/test_portable_distribution.py) on the
   tracked candidate before delivery; configured CI remains authoritative.
4. Use the distribution's feature-branch and reviewed PR path. On authorized
   local adoption, use the reviewed source and exact-target chezmoi preview,
   apply and readback. Verify discovery in each claimed client. Report source,
   installation and discovery separately; product API access is not an acceptance
   requirement.

One Build primary owns the router, shared files, lock, integration checks and
delivery. The three pinned trees can be reviewed independently now. Package
the Fabric roots once their shared paths are mapped; perform integrated routing
and projection checks once all roots are present. This is one distribution
change with one install set. Record the changelog entry at completion.

**DBSCTR applicability plan** (bind to the committed profile at Build time).
All required gate results start `pending`; Release is `not_run`. There are no
requested gate exceptions. Deploy and Operate cover local installation, native
discovery and drift recovery; Maintain/Retire covers source updates and removal.

```json
{
  "profile": "docs/specs/dotfiles_ai_distribution/PROFILE.md",
  "gates": {
    "domain": {"applicability": "required"},
    "behavior": {"applicability": "required"},
    "spec": {"applicability": "required"},
    "contract": {"applicability": "required"},
    "test_driven_implementation": {"applicability": "required"},
    "refactor": {"applicability": "required"},
    "review_integrate": {"applicability": "required"},
    "release": {"applicability": "not_applicable", "reason": "The profile distributes skill files through Git and chezmoi; it publishes no separate versioned artifact."},
    "deploy": {"applicability": "required"},
    "operate": {"applicability": "required"},
    "maintain_retire": {"applicability": "required"}
  }
}
```
