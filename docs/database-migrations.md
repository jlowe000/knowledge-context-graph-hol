# Database migrations on dev

**Development schema target: 2.3.0**, with 132 project migrations ending at `2.3.0-reflection-ready`. This source successor appends eight reflection steps after the 124-step `2.2.0-release-ready` baseline. All historical payloads, verifiers and receipts remain part of the immutable chain. Isolated SQLcl/Liquibase clean installation and the 2.2.0-to-2.3.0 upgrade passed the 132-migration full verifier. Independent upgrade checks preserved every field of the original 124 migration receipts and the seeded context, revision, question, answer, note and captured-evidence identities and wording. Repeating the update preserved every field of all 132 project and 133 Liquibase receipt rows.

The single-block installation attempt failed with `ORA-04036` and is not a passed route. The successful native installation results use SQLcl/Liquibase. App Builder ZIP installation and Database Actions UI transport remain unverified for this source candidate. A generated installer is not an installation result; native APEXlang import does not prove App Builder ZIP installation.

The [published 2.2.0 four-route record](../db/verification/release-v2.2-paths-validation.json) covers that release's APEX-led and SQL-first clean/upgrade routes within its recorded scope. It does not establish a 2.3.0 native export, release package or DEV-led Liquibase rehearsal. The [2.1.0 record](../db/verification/release-v2.1-paths-validation.json), [numbered-build validation](dev-build-lifecycle.md#validation-scope), [2.0.0 SQL-first record](../db/verification/release-v2-paths-validation.json), [context-search record](../db/verification/context-search-validation.json) and [deletion record](../db/verification/context-delete-validation.json) remain historical. Check a native export receipt's exact source/version before use; earlier exports do not install the reflection candidate.

Use [build lifecycle](dev-build-lifecycle.md) to decide between an in-place migration and a new `KCV_V<KCV_MAJOR>_<KCV_BUILD>` replacement, using the [deployment parameters](deployment-parameters.md). An in-place migration retains the owner/workspace/app identity. A replacement gets new identities and an empty personal library; retirement is a separate administrator operation, not a Liquibase rollback.

**Version boundary:** 2.3.0 is a development-source target, not a published learner release. The intended predecessor is the verified 2.2.0 schema checkpoint. Earlier checkpoints such as `2.1.0-apl-r4-ready` and `2.0.0-c3-r7-ready` remain historical upgrade steps, not current completion. Do not rename them, rewrite their hashes or infer a supported release route from a new `VERSION` value.

**Historical v2.0.0 validation (C2–R4):** the following three paragraphs retain the results and limitations of those earlier candidates.

The [24 November native migration record](../db/verification/native-validation.json) records successful SQLcl/Liquibase execution on isolated Serverless schemas: all 48 project migrations, fresh and verified-v1 upgrade routes, repeat updates, exact schema/program checks, concurrent-runner exclusion and failure/recovery probes. Generated Worksheet SQL also passed fresh/adoption/upgrade/repeat and subsequent Liquibase-entry tests through SQLcl. The Database Actions browser upload/copy transport has not been tested for these v2 bundles. The initial timestamp-index verification correction and later append-only identity correction are recorded explicitly; this is not full-v2 or release acceptance.

The accepted R2 chain contains 69 project receipts and 70 Liquibase changesets including the registry bootstrap. The initial native attempt completed fourteen C3 steps, then failed to compile the scenario body. Its unaccepted four-entry suffix is explicitly retired and retained as audit evidence. Five new r1 steps replace that suffix and add a separate model-reset audit correction. All 62 already completed payloads, postconditions and execution wrappers remain unchanged. The r1 update and independent repeat passed native source/schema checks, preserved the retired failure audit and passed the isolated legacy-request index fixture. Runtime observation testing then required two additional r2 steps. R2 then passed native update, an independent Liquibase no-op repeat and the generated Worksheet upgrade rerun through SQLcl, with exact unchanged receipts and zero invalid project objects. Fresh installation, v1 adoption/upgrade and Database Actions browser transport remain pending for this increment; the C2 acceptance record does not certify those new routes.

R3 appends three replacement package bodies and a new readiness checkpoint, giving **73 active project migrations and 74 Liquibase changesets**. It preserves every R2 payload, postcondition and execution wrapper. The [R3 validation record](../db/verification/c3-r3-validation.json) retains that candidate's native/browser evidence and expiry-continuation limitation. R4 appends seven steps, giving **80 active project migrations and 81 Liquibase changesets**, while preserving all 73 preceding migrations and their wrappers. The separate grounded-task registration below remains required; a schema checkpoint alone does not configure model routing.

Use SQLcl's Liquibase integration for developer schema changes. The [local Bash setup](dev-connection-setup.md) reuses Java/SQLcl or downloads missing tools without a container. Earlier Oracle Linux native acceptance used SQLcl 26.2.1.209.2118 and Java 21.0.12.1; its database checks are recorded separately from local tool startup. Run migrations as the dedicated project schema owner, never ADMIN. ADMIN is used only for separately reviewed bootstrap/grants. Keep credentials, saved connections, wallets, generated test data and private logs outside Git.

## What is managed

| Artifact | Responsibility |
| --- | --- |
| `db/manifest.json` | Explicit dependency order, immutable payload/verification hashes, baseline identity and target product version. |
| `db/baseline/contract.json` | Public v1 table/column/constraint and program inventory anchored to the recorded dev commit. |
| `db/baseline/payloads/` | Frozen v1 static schema/program source, not a dump of a live instance. |
| `db/changes/` | Frozen feature and correction payloads through the current manifest checkpoint, with exact postconditions. |
| `db/retired/` | Hashed evidence for an unaccepted failed candidate, excluded from the active execution chain. |
| `db/generated/` | Generated one-unit migration wrappers used by Liquibase. |
| `db/changelog.xml` | Ordered baseline and feature changelogs. |
| `db/baseline/adopt.sql` | Verify an existing v1 installation before recording baseline receipts. |
| `db/recovery/` | Per-step reconciliation that succeeds only after physical postconditions are satisfied. |
| `sql/install/*schema*.sql` | Generated fresh, adoption, upgrade and verification scripts for Worksheet acceptance. |

These scripts manage static project objects. They do not create users, enable Java, create credentials/profiles, copy content, register agents, create model conversations or create personal RDF overlays. Fresh setup still needs the documented prerequisites, RDF network, profile registration, dataset loading and deliberate agent setup. Existing setup retains these objects. Never run old raw `CREATE TABLE` scripts after the generated schema installer.

**Historical v2.0.0 R4 runtime setup / optional headless route:** after applying R4 to an existing configured app, run [16_refresh_grounded_answers.sql](../sql/extensions/16_refresh_grounded_answers.sql) as the lab owner. This repeatable runtime step creates or refreshes the grounded answer task with no tools and creates `KCV_GROUNDED_TEAM` if absent. The application supplies evidence retrieved before dispatch; proposed context changes retain their existing route. It preserves existing teams and conversations. On a fresh schema without the QA agent it explicitly defers registration: first configure a working model profile, then run the initial [03_scenario_agents.sql](../sql/extensions/03_scenario_agents.sql). Do not rerun initial agent creation on an already registered installation. Script 15 remains the historical R3 route and does not install the R4 grounded task.

`KCV_SCHEMA_MIGRATIONS` records the expected payload/postcondition digest, product version, phase and completion for each step. It is separate from Liquibase's `DATABASECHANGELOG` and lock. Completed receipts are not trusted without postcondition checks. Oracle DDL commits independently; the wrappers make interrupted work visible rather than claiming a transactional rollback of the schema.

## Check the local artifacts first

From the dev repository in Oracle Linux:

```bash
python scripts/build_database_installers.py --check
python -m unittest discover -s tests -p test_migrations.py -v
```

Use the repository's Python environment if dependencies are not on your path. These commands verify hashes, current-source consistency, ordered dependencies, exact SQL payload preservation and the generated artifacts. They make no database connection. `VERSION` supplies the maintained product version; the manifest's target must match it.

## Fresh isolated schema

Use the [complete fresh dev deployment route](fresh-dev-deployment.md) for parameterized ADMIN bootstrap, a build-specific owner connection, runtime configuration, dataset loading and a new APEX app. Give the schema and workspace the same numbered-build name. Connect SQLcl as that actual owner and work from the repository root. Validate runner compatibility when changing SQLcl/Liquibase versions.

Before the Liquibase commands, use SQLcl `cd /path/to/knowledge-context-graph-hol` with your actual repository path. A previously executed script under `work/` can change relative-path resolution; do not assume a shell working directory or script header left Liquibase at the repository root.

```sql
lb validate -changelog-file db/changelog.xml
lb status -changelog-file db/changelog.xml
lb update -changelog-file db/changelog.xml
@sql/install/02_verify_schema.sql
```

Expected current contract: 132 COMPLETE project migration receipts, ending at `2.3.0-reflection-ready`, with valid package objects and complete postconditions. Check the generated changelog for Liquibase's additional bookkeeping rather than treating its row count as the project receipt count. A second `lb update` should report no pending changes; rerun the full verification SQL to check physical schema/program state. The marker denotes the installed schema contract, not browser/model or release acceptance. Record native results for this exact DEV-led execution path; the curated-package rehearsals do not substitute for it.

No credentials or environment-specific source rows are part of the baseline. Its built-in `SCHEMA_VERSION = 1` setting is retained for compatibility; the full migration receipts identify later objects. Do not infer the complete schema version from that old setting alone.

## Upgrade an existing migration-managed development installation

Preserve the existing schema, application ID, public collection and personal runtime rows. Connect as the project schema owner using the private SQLcl setup. `ALTER SESSION SET CURRENT_SCHEMA` does not establish an owner session and is rejected by the migration runner.

1. Put the target application into a maintenance window and wait for active requests to finish. Setting a database flag alone cannot stop an already running application request. Preserve any other installations outside the migration scope.
2. Record counts of existing contexts, conversations, turns and observations without exporting their contents. When upgrading an installation that already has reflection versions, include those counts too. Record the current migration checkpoint and application identity.
3. Run the same `lb validate`, `lb status`, `lb update` and verification commands shown above. Do not recreate users, repeat raw table initialization, re-adopt an already recorded baseline or reset migration checksums.
4. Confirm 132 active COMPLETE project receipts, the `2.3.0-reflection-ready` checkpoint, no invalid project objects and unchanged existing runtime row counts using the full verifier. The `integration-test/verify_migration_legacy_requests.sql` fixture uses and removes its own reserved probe table, but its historical owner allowlist rejects numbered builds. Review a private adapter with the exact isolated owner guard and cleanup scope before running it on a numbered build; retain the diff/results. Do not remove the guard or admit every `KCV_` schema.
5. Preserve the existing credential, profile, public collection and conversation runtime. Do not repeat raw credential/profile/agent setup before importing the new app. The older `16_refresh_grounded_answers.sql` remains an optional historical/headless refresh, not an extra normal setup step.
6. Import the compatible native APEXlang application using the same application ID, complete [owner binding and setup readiness](deployment-owner-binding.md) through the runtime app's installer account (retain ready resources; register missing conversation components only), then run the personal-journey and existing sample checks before reopening the application. Verify a follow-up question records evidence for that answer and any incomplete response is visibly labelled. Keep any unresolved native/model/browser checks explicit in the candidate record.

On the development installation that encountered the initial compile error, one additional original FAILED receipt remains as audit evidence. The new checkpoint does not convert it to COMPLETE.

**Historical v2.0.0 schema additions (C3/R4–R7):** R4 adds `CALL_ORIGIN` with a `LEGACY` default to retained retrieval events and nullable `MODEL_STARTED_AT` to response runs. New events use `APPLICATION` or `AGENT`; old trace JSON omits the new origin and missing timestamp. The final checkpoint recompiles dependent package bodies and functions and checks their exact source. These changes do not rerun historical answers.

R5 adds an empty deletion journal and resource manifest, the `KCV_CONTEXT_DELETE` package, and replacement access/context/journey bodies. Normal access is fenced once deletion starts; cleanup can resume after an interruption. The schema migration itself deletes no context, conversation or graph.

Historically, R6 added private derived search chunks, `KCV_CONTEXT_SEARCH`, and save/apply refresh hooks. Its native long-multibyte-query test exposed `ORA-12733`; R7 superseded the search body with fixed-pattern normalization and literal token matching, and added the then-current readiness checkpoint. Earlier applied payloads remain immutable. The reflection app requires the complete 2.3.0 chain and full schema/program verifier ending at `2.3.0-reflection-ready`; the older R7 checkpoint alone is insufficient. Model privileges, loading and backfill remain separate runtime steps in [context search setup](context-search.md).

The C3 table changes add nullable fields to existing chat and response records. The response request-token index uses a conditional expression so legacy responses with NULL tokens remain valid; only non-NULL per-conversation request tokens are unique. New attachments, operation journals and model-boundary tables start empty. Package specifications precede dependent bodies, and the final step recompiles the fixed project function inventory before verifying the complete source contract. These migrations do not backfill personal identities, publish contexts or create model conversations.

## Reflection schema successor

The new table starts empty. Existing notes, answers and evidence are preserved without fabricated reflection backfill. [The reflection API](my-contexts-api.md#optional-answer-reflections-and-version-history) records one immutable version per accepted save and inherits context archive/deletion rules.

| Position | New migration responsibility |
| --- | --- |
| 125 | `2.3.0-reflection-001-kcv_reflection_versions`: reflection storage and constraints |
| 126–127 | `002-kcv_reflections-package` and `003-kcv_reflections-package-body` under the `2.3.0-reflection-` prefix: exact-answer history and versioned save |
| 128–129 | `004-kcv_context_delete-package-body` and `005-kcv_apex-package-body`: deletion inventory/purge and authenticated dispatch |
| 130 | `2.3.0-reflection-006-backend-ready`: nonrecursive backend checkpoint |
| 131 | `2.3.0-reflection-007-kcv_deploy_contract-package-body`: replacement deployment contract |
| 132 | `2.3.0-reflection-ready`: complete schema/program checkpoint |

Manifest dependencies install the table and reflection package before dependent deletion/APEX bodies. Position 130 verifies the backend prefix without the replacement deployment-contract body; the final checkpoint verifies that body and complete current contract. These checkpoints preserve historical readiness receipts and both retirement guards. Numeric SQL filenames alone are not execution order. Do not run the maintained reflection scripts over a migration-managed schema in place of the generated installer.

During native acceptance, verify existing row identities/content remain unchanged, initial reflection history is empty, deliberate saves append versions, exact replays do not add rows, and all versions participate in context deletion. Use only scoped synthetic fixtures. Schema checks and local tests do not establish these runtime outcomes.

## Adopt an existing v1 Worksheet installation

**Historical v1 → v2.0.0 adoption procedure.** The commands in this section describe the earlier rehearsal and must be reproduced in its matching historical checkout. For the published learner distribution, follow its version-specific bridges: [v1 → v2.0.0](../release-docs/docs/migrate-to-v2.md), [v2.0.0 → v2.1.0](../release-docs/docs/migrate-to-v2.1.md), then [v2.1.0 → v2.2.0](../release-docs/docs/migrate-to-v2.2.md). The historical adoption result does not establish a direct v1 → v2.3.0 deployment.

Use an isolated copy/test installation for initial native acceptance. The baseline verifies expected columns, datatypes, nullability, defaults, identity columns, keys, foreign keys, check constraints, indexes and installed program text. Full-line comments and blank lines are ignored in program comparison; substantive source differences are rejected. The current baseline assumes BYTE semantics for unspecified VARCHAR2 lengths and preserves explicitly declared CHAR semantics in new fields.

```sql
@db/baseline/adopt.sql
lb validate -changelog-file db/changelog.xml
lb update -changelog-file db/changelog.xml
@sql/install/02_verify_schema.sql
```

Adoption first verifies the existing baseline, then creates the project receipt registry and records only the verified v1 steps. The normal Liquibase update executes those verified wrappers as no-ops and records its own ledger before applying new steps. This avoids manually fabricating Liquibase rows or blanket `changelog-sync`. Do not bypass a failed adoption by changing expected hashes or synchronizing pending feature changes.

If the actual v1 deployment differs, stop and inspect the specific object named by the verifier. A package's valid status alone does not prove it matches the baseline. Resolve a legitimate supported variant through a reviewed baseline contract or upgrade path, rather than weakening the check to object existence.

## Independent Worksheet and APEX-led acceptance

The published learner route uses Database Actions SQL Worksheet for SQL-first installation. Its [2.2.0 four-route record](../db/verification/release-v2.2-paths-validation.json) and [version-specific instructions](../release-docs/docs/installation-paths.md) cover that curated distribution. APEX-led installation is the separate App Builder ZIP and guarded Supporting Objects route. A release is a distribution of tested artifacts, not a merge of development source.

| Entry path | Version-specific route |
| --- | --- |
| Empty project schema, published target 2.2.0 | Use the matching distribution's [SQL-first clean guide](../release-docs/docs/fresh-serverless-deployment.md), ordered fresh schema parts and full verifier. |
| Published 2.1.0 schema | Follow the [direct 2.2.0 upgrade guide](../release-docs/docs/migrate-to-v2.2.md), preserving existing data and receipts. |
| Earlier published schema | Complete the documented intermediate bridges above before the direct 2.2.0 upgrade. Do not combine scripts from different packages. |
| Development target 2.3.0 | Prefer the SQLcl/Liquibase steps above. Generated Worksheet scripts require their own native acceptance; no 2.3.0 learner transport or package result is claimed. |

Use Run Script and check the result after each file when following the supported Worksheet route. The published curated rehearsals used ordered smaller schema parts; combined-file Worksheet transport remains a separate check. The development install/upgrade bundle has one outer PL/SQL block that stops on the first error, even if Worksheet normally continues later blocks. It executes the same immutable SQL payloads and postconditions as Liquibase. Superseded steps use the verified-history rules below. This does not undo DDL already committed; failed steps remain recorded. Literal ampersands are encoded to prevent substitution prompts without changing the executed SQL.

### Development schema checkpoint

After separately executing the full 2.3.0 verifier, inspect its final receipt:

```sql
SELECT migration_id,product_version,phase
FROM kcv_schema_migrations
WHERE migration_id='2.3.0-reflection-ready';
```

Expected: one row with `migration_id = 2.3.0-reflection-ready`, `product_version = 2.3.0` and `phase = COMPLETE`. The full verifier must also confirm all 132 project migrations and the current physical/program contract with no invalid project objects. This single receipt does not establish application, ownership, model or browser readiness. Complete the [owner-binding/setup checks](deployment-owner-binding.md) and [reflection user-flow checks](my-contexts-manual-test.md#reflection-review-checks), recording each unexecuted route explicitly. Earlier native and release results do not certify this successor.

## Adding a migration

1. Edit the maintained SQL source, review the change and choose a new ordered migration ID. Never change a published payload or reuse its ID for different SQL.
2. Freeze one executable SQL/PLSQL unit into `db/changes/<version>/`. For packages, install all required specifications before dependent bodies. Freeze explicit postconditions with it.
3. Add its manifest row with SHA-256 hashes, source/unit provenance and dependencies. Candidate source files must match their latest frozen payloads. Do not reference a mutable package source file from an already-published changeset.
4. Run `python scripts/build_database_installers.py` to regenerate wrappers, changelogs, recovery and Worksheet scripts; then run the check/tests above.
5. Apply it through SQLcl to an isolated native target. Check compilation, fresh/upgrade paths, rerun behavior and failure recovery. Keep the result separate from local tests.

New migrations that alter an earlier table/program must define which earlier postconditions they supersede at the new schema head. The historical v2.0.0 C2 identity correction demonstrates this: it appends a new access specification, body, dependent-body compilation and `2.0.0-c2-identity-ready` checkpoint. The original access SQL, receipts and Liquibase checksums remain unchanged. The strict v1 verifier still describes the v1 baseline; it is not a generic verifier for arbitrary future schema states.

A manifest `supersedes` relationship replaces an earlier *current-state postcondition*, never its recorded history. The final verifier requires both the historical receipt and the exact successor digest/COMPLETE receipt, then checks the successor's actual program text and VALID status. Worksheet skips an old wrapper only after the same proof. If the successor is incomplete, the old physical contract must still pass; an interrupted specification/body replacement therefore fails closed and needs deliberate recovery before normal replay.

C3 also supersedes full baseline table/program contracts. Its additive column checks retain the entire earlier table contract, including original columns, keys and constraints. The Worksheet upgrade's opening gate verifies the newest completed successor when one exists, and the original contract otherwise; it always requires the original baseline receipt. This supports both a first upgrade and a completed-upgrade rerun without prematurely accepting pending work. Raw-v1 adoption intentionally remains a strict v1 check.

When an installation made through Worksheet later enters Liquibase, old `sqlFile` content is still immutable. A `sqlCheck` precondition on each superseded change can mark that historical entry as ran **only** after verifying its exact historical receipt, a COMPLETE successor with matching digest and the successor's physical postconditions. Missing successors use normal execution; failed verification HALTs. This is not blanket `changelog-sync` and does not mark pending feature work complete. The runner's ledger remains separate from the project receipts. See the [Liquibase precondition contract](https://docs.liquibase.com/oss/user-guide-4-33/what-are-preconditions).

## Failure and recovery

Inspect the specific step before proceeding. The original known retired C3 failure remains visible in this query after successful replacement; inspect the retirement record and run the full verifier to distinguish it from a new active failure:

```sql
SELECT migration_id,phase,error_code
FROM kcv_schema_migrations
WHERE phase<>'COMPLETE';
```

The shared `DBMS_LOCK` migration lock survives DDL commits and prevents another cooperating runner from entering the same step concurrently. A Liquibase lock alone is not an application maintenance gate. Later upgrades that change active runtime objects must also block/drain application writes as defined in the implementation plan.

An invalid package, a missing prerequisite or a partially installed object cannot receive a successful receipt. Investigate and fix the actual cause through a reviewed procedure. For physically complete work whose receipt was interrupted, the matching `db/recovery/<migration-id>.sql` requires the actual schema-owner session, acquires the same lock and verifies the exact postconditions and digest before reconciling it. It does not rerun DDL, clear a live lock or create a missing object. If postconditions are not met, recovery fails; do not mark the step complete manually.

### Retired initial C3 candidate

**Historical v2.0.0 failure and recovery:** the exact IDs below identify preserved audit records and successor steps. They are not alternative final checkpoints for the 2.3.0 source candidate.

The first native C3 attempt failed at `2.0.0-c3-015-kcv_scenario-package-body` with ORA-24344 because `PRIOR` was used as a PL/SQL identifier. The [retirement record](../db/retired/2.0.0-c3-initial/retirement.json) preserves the original manifest and hashes of the applied prefix and unaccepted suffix. The replacement changesets have new IDs; the original failed receipt, error and timestamps are never modified. The unexecuted old suffix is excluded from both active Liquibase and Worksheet routes.

The guard accepts either no retired receipts (fresh installation), or the exact original failed digest, product version, FAILED phase, error code and empty completion timestamp. The other retired entries must be absent. If a Liquibase ledger exists, none of the retired IDs may have a row there. Unexpected states halt; this is not a general rule for ignoring failed migrations.

For the affected installation, keep the application in maintenance and run the normal active changelog update. Its next pending step is `2.0.0-c3-r1-001-kcv_scenario-package-body`, dependent on the already complete C3 step fourteen. The Worksheet install/upgrade bundles have an additional narrow preflight: only the verified retired failure triggers the reviewed replacement suffix before the ordinary baseline gate. This repairs invalidated package bodies before checking their current contracts. Fresh installations do not enter that branch. Both routes finish with the same source, receipt and retirement checks.

The separate `2.0.0-c3-r1-004-kcv_personal_journey-package-body` correction records a model-reset error on an already applied adoption operation. It supersedes the current-state check of the original C3 step fourteen while retaining that step's exact completed history. Neither correction publishes contexts or changes existing conversation data.

The r1 migration chain subsequently passed native upgrade, no-op replay, exact source/schema verification and the legacy request-index fixture. Runtime testing identified ORA-40573 while saving a personal observation: a JSON object method was evaluated directly by the SQL INSERT. `2.0.0-c3-r2-001-kcv_scenario-package-body` instead materializes the CLOB in PL/SQL before inserting it. The new r2 readiness checkpoint verifies that corrected body. These are ordinary additive migrations; all 67 applied r1 migrations remain active and unchanged. The Worksheet retirement preflight uses verified successor checks, so a completed r2 installation can rerun without comparing its current body to obsolete r1 source.

Record invalid-package, changed-checksum and interrupted-DDL tests before native acceptance. Preserve existing application data during fallback; there is no automatic destructive rollback. JAVAVM remains enabled.

See [SQLcl Liquibase commands](https://docs.oracle.com/en/database/oracle/sql-developer-command-line/26.1/sqcug/liquibase.html) and the [My Contexts implementation plan](my-contexts-implementation-plan.md).
