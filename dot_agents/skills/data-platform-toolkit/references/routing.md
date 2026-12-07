# Data platform routes

Choose by platform, artifact, and requested operation. Use project evidence
first; ask which platform only when the distinction affects the answer. A
generic Spark file, pipeline, plan, or incidental platform mention needs no
specialist. For mixed work, select the relevant skill for each boundary.
Invoke any named specialist directly through native discovery.

| Task evidence | Specialist |
|---|---|
| Write or review Kusto Query Language with a supplied schema, including offline query work | `kql` |
| Fabric Eventhouse database: query live data, define KQL tables, ingest, or add materialized views | `eventhouse-cli` |
| Fabric Eventstream: connect sources and destinations or transform events before ingestion | `eventstream-cli` |
| Fabric Event Schema Set: manage event schema definitions | `eventschemaset-cli` |
| Fabric Activator: trigger rules and actions from signals | `activator-cli` |
| Fabric Spark: notebooks, lakehouses, environments, Spark jobs or monitoring | `spark-cli` |
| Fabric Warehouse or Lakehouse SQL analytics endpoint: T-SQL | `sqldw-cli` |
| Fabric SQL database: transactional T-SQL | `sqldb-cli` |
| Fabric Dataflow Gen2: Power Query authoring, refresh, or consumption | `dataflows-cli` |
| Design a Fabric bronze/silver/gold architecture spanning workloads | `e2e-medallion-architecture` |
| Build or review Fabric Project Osmos workspace instructions | `project-osmos` |
| Search Fabric catalog items by term and filters | `search-consumption-cli` |
| Browse or curate OneLake catalog metadata, endorsements, or shortcuts | `onelake-catalog-cli` |
| Inspect a Fabric database's Database Hub health and history | `databasehub-cli` |
| Manage Fabric workspace policy definitions or assignments | `fabric-policies-cli` |
| Inspect mirroring health for an Azure Monitor mirrored catalog | `azmon-mirroredcatalogs-operations-cli` |
| Estimate Fabric capacity or workload cost | `e2e-fabric-cost-estimation` |
| Connect or synchronize a Fabric workspace with Git | `git-integration-operations-cli` |
| Promote Fabric items between environments through a deployment pipeline | `deployment-pipelines-authoring-cli` |
| Configure a Fabric Variable Library and its value sets | `variable-library-cli` |
| Author a Power BI semantic model: TMDL, measures, relationships or roles | `semantic-model-authoring` |
| Author or edit a Power BI report definition and layout | `powerbi-report-cli` |
| Ask a question of a Fabric IQ semantic model through configured MCP | `fabriciq` |
| Author a Fabric ontology and its entity relationships | `ontology-cli` |
| Author or edit a Fabric Plan item | `plan-cli` |
| Move a Databricks workload into Fabric | `databricks-migration` |
| Move an Azure Synapse workload into Fabric | `synapse-migration` |
| Move an Azure HDInsight workload into Fabric | `hdinsight-migration` |
| Move an Azure Data Factory or Synapse data pipeline into Fabric Data Factory | `pipeline-migration` |
| Use the native `fab` executable for Fabric workspaces, items, or API operations | `fabric-cli-core` |
| Use `fab` for Power BI workspaces, reports, or semantic model operations | `fabric-cli-powerbi` |

For native Databricks work, use the canonical [Databricks task
table](../../dbsctr/references/database-specialists.md#databricks). For example,
a Lakeflow definition selects `databricks-pipelines`; a Databricks SQL
warehouse selects `databricks-dbsql`. An explicit move into Fabric selects the
matching migration skill above.

Select `fab` guidance when the request uses `fab`. For a Fabric workload's
REST recipe, use that workload's guidance, often using `az rest`. A syntax
question, supplied schema, or draft can be handled offline. A live Fabric IQ
query requires its configured MCP server; if it is missing, report the gap
and offer static help with the supplied artifacts. Read-only inspection never
authorizes a terminal write from an authoring recipe.
