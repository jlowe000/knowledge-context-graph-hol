# Choose an installation path

**v2.3.0 installation requirements.** Review the [package requirements](../db/verification/release-v2.3-paths-validation.json) and [acceptance-evidence guide](scenario-validation.md). Obtain separately the matching acceptance record, actual execution clients and saved-work limits from the publisher or facilitator. A package version, requirements file or historical pass is not publication approval or acceptance of different artifact bytes.

If you already have an app URL and individual login, go to [My Contexts](../labs/my-contexts/my-contexts.md). Installation is a facilitator task, not a requirement for every learner.

## Choose the experience and starting state

| Experience | Empty project schema | Existing published v2.2.0 installation |
| --- | --- | --- |
| **APEX-led** | [New application ZIP](apex-led-installation.md), Supporting Objects **Install**, then guided setup | [Replace the same application](apex-led-upgrade.md), Supporting Objects **Upgrade**, then readiness |
| **OCI / DBA-led** | [SQL-first clean installation](fresh-serverless-deployment.md) through Worksheet | [SQL-first v2.2.0 to v2.3.0 upgrade](migrate-to-v2.3.md), preserving the app ID |
| **DEV-led** | [Dev deployment environment](https://github.com/jlowe000/knowledge-context-graph-hol/blob/dev/docs/fresh-dev-deployment.md) for your adaptation | Dev's immutable migration/development workflow |

The package targets an **empty schema** or the **verified published v2.2.0 baseline**. Match the intended starting state to the required route and its separate [acceptance evidence and execution limits](scenario-validation.md) before using the package for a workshop.

For v2.1, first use the complete [published v2.2 package](https://github.com/jlowe000/knowledge-context-graph-hol/tree/v2.2.0) and its matching [upgrade selector](https://github.com/jlowe000/knowledge-context-graph-hol/blob/v2.2.0/docs/installation-paths.md). For v2.0 or v1, follow that selector's earlier published bridges before the v2.2 step. Keep each version's schema, app and guide together. Direct upgrades from v2.1, v2.0 or v1 to v2.3 are unsupported. Unknown, customised or partially failed schemas require review; do not guess a checkpoint.

Clean means a new empty project schema, possibly on an approved existing database. It does not mean deleting an installation. Upgrades preserve the owner, workspace, app ID, accounts, collection, credentials, contexts, conversations and evidence.

## Use one matching package

Record the package version, source commit and artifact hashes privately. Use matching schema, app, setup and dataset files. In a distribution obtained from the `release` branch, import the intact `apex/kcv-explorer.apx.zip`; the downloaded repository archive must first be extracted to locate it. A separately supplied `kcv-explorer-2.3.0.apx.zip` is the same application transport when its hash matches. If a complete distribution ZIP is supplied, extract it for the learner guides and SQL-first files. Check the included manifest/provenance and the publisher's matching acceptance evidence. A GitHub source archive is not an APEX application ZIP. The presence of these files does not imply that a v2.3 tag or GitHub Release has been published.

| Artifact | Purpose |
| --- | --- |
| `apex/kcv-explorer.apx.zip` | App Builder import with guarded Supporting Objects clean/upgrade scripts |
| `apex/kcv-explorer.sql` | Standard SQL app definition; import alone does not install the backend or complete readiness |
| `sql/install/schema-parts/README.md` | SQL-first ordered fresh/upgrade parts |
| `sql/install/00_install_schema.sql` / `01_upgrade_schema.sql` | Combined alternatives to the corresponding schema parts |
| `sql/install/02_verify_schema.sql` | Full receipt, physical-object and program-source verification |
| `sql/install/20_install_apex.sql` / `20_upgrade_apex.sql` | SQL-first new-ID / existing-ID app installation |
| `sql/install/03_bind_deployment_owner.sql` | SQL-first binding after app import |
| Dataset manifest/caller, package requirements and separate acceptance evidence | Identify public content, required routes and actual results tied to exact artifacts |

Stop if required files are absent. Do not substitute the new-app installer for an upgrade, mix branches or treat the Supporting Objects status label as full physical verification.

The v2.3 target requires **132 COMPLETE project migrations**, checkpoint `2.3.0-reflection-ready`, valid matching program source and no invalid project objects. This is the required result, not an observed installation. Use the full verifier; a receipt count alone is insufficient. Worksheet installation does not need a Liquibase ledger.

Deployment names use the [target parameters](apex-led-administrator-preparation.md#2-choose-the-owner-route). Version numbers in checkpoint queries, supported upgrade baselines, compatibility requirements and published release links remain explicit: they identify the actual package contract or recorded evidence, rather than values to substitute for a new build.

## Common readiness and handoff

All three experiences finish through the runtime app's [Deployment setup](deployment-setup.md#apex-guided-setup) for credentials, profile and runtime readiness. Complete static schema installation, create a native APEX workspace-administrator installer and separate learners, import the app and establish owner binding first. No pre-created model credential/profile is needed just to import the app. Manual/headless owner SQL remains an explicit alternative, not a duplicate prerequisite. Its six checks are Database objects, Graph network, Model profile, Model connection test, Conversation components and Public collection. All six READY does not enable learners automatically: **Enable learning** is explicit. A manual greeting does not record the setup API's model-test result.

Use one method per installation/loading step. Supporting Objects performs its own owner binding. SQL-first import requires the separate generated **03 binding** step; skipping it leaves the app gated even when the model and collection work.

## Preserve work and recover deliberately

Before upgrading, arrange a restorable backup/recovery plan and maintenance window. Keep the old app definition and privately record identities and work counts. An application export does not back up learner rows, native graphs, credentials or accounts.

Before upgrading, stop learner traffic and let requests finish before changing code. Keep JAVAVM enabled. DDL/native operations may commit independently; browser cancellation or one rollback does not reverse an upgrade.

At a failure or timeout, stop dependent steps and use [recovery](deployment-recovery.md). Preserve receipts and codes; do not clear history, reset accounts, overwrite credentials or delete graphs to make checks pass.

After either route, check [Journal](../labs/my-contexts/my-contexts.md#task-6-review-one-conversation-in-journal) in an owned conversation and reopen its saved evidence. Also follow the [optional reflection task](../labs/my-contexts/my-contexts.md#task-7-record-an-optional-reflection-on-one-answer): save your wording beside one answer, edit it as a new version, then reopen its history. Missing Journal or Reflection and history controls in an owned saved conversation indicate a package/application mismatch to investigate; do not recreate conversations or repeat questions to compensate.
