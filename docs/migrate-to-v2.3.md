# SQL-first upgrade from v2.2.0 to v2.3.0

**v2.2.0 to v2.3.0 SQL-first upgrade through Database Actions.** Review the [installation requirements](../db/verification/release-v2.3-paths-validation.json) and matching external acceptance evidence with its [preservation and execution limits](scenario-validation.md). SQLcl results alone do not verify this Database Actions walkthrough. Start only from the verified published v2.2.0 installation. Older versions first use the [published bridges](installation-paths.md#choose-the-experience-and-starting-state), with each version's complete matching package.

This upgrade retains the owner, workspace, application ID, learner accounts, model credential/profile, public collection and saved personal work. It does not create a replacement installation, reload the collection or disable JAVAVM.

## 1. Prepare the baseline

Arrange a maintenance window and restorable recovery plan. Keep the old app export and versioned package privately; an application export does not back up database rows, graphs, credentials or accounts. Stop learner traffic and let requests finish. Record the app/schema/workspace identity and meaningful context/revision/conversation/evidence comparisons, including a saved answer to reopen afterward.

Sign into the actual owner's Worksheet. ADMIN with a changed CURRENT_SCHEMA is not the owner. Verify the published v2.2 package's full physical/program contract; a checkpoint query alone is insufficient:

```sql
SELECT USER FROM dual;
```

```sql
SELECT migration_id,product_version,phase
FROM kcv_schema_migrations
WHERE migration_id='2.2.0-release-ready';
```

The baseline requires 124 COMPLETE project receipts and this COMPLETE v2.2.0 checkpoint. Unknown hashes, custom objects or partial receipts require review. Do not fabricate receipts, run v1 adoption helpers or bypass guards.

## 2. Upgrade and verify the backend

Choose **one execution form**: the complete [01_upgrade_schema.sql](../sql/install/01_upgrade_schema.sql) file or each numbered **upgrade** part in the [schema-parts guide](../sql/install/schema-parts/README.md). Both contain the same ordered canonical steps. Load complete files with Worksheet **Open File/upload SQL**, then use **Run Script (F5)**. Do not split PL/SQL blocks. Use the execution form covered by the matching [acceptance evidence and limits](scenario-validation.md). A technical installer may use SQLcl with the same complete files and authenticated owner connection; this does not establish a Database Actions walkthrough. No local tooling is required for the Worksheet route.

If upload is rejected before execution, parts remain an alternative. Once migration starts, or a timeout makes its state uncertain, inspect receipts and [recovery guidance](deployment-recovery.md) before switching forms or retrying. Do not run both as separate upgrades.

Run [02_verify_schema.sql](../sql/install/02_verify_schema.sql) separately. Expect 132 COMPLETE project migrations, checkpoint `2.3.0-reflection-ready`, matching physical/program checks and no invalid project objects. Earlier DDL may already be committed on an error; stop dependent steps and use recovery.

```sql
SELECT migration_id,product_version,phase
FROM kcv_schema_migrations
WHERE migration_id='2.3.0-reflection-ready';
```

Expected: one COMPLETE row for version 2.3.0. This does not replace the full verifier, model readiness or learner evidence checks.

## 3. Replace the same app and establish binding

Choose one application execution form in the authenticated owner's Worksheet:

- **Bind prompts:** open [20_upgrade_apex.sql](../sql/install/20_upgrade_apex.sql). Select its complete outer DECLARE through final END, excluding the slash, and choose **Run Statement**. Supply the existing app ID and matching schema/workspace/alias.
- **Full-file F5:** open [20_upgrade_apex_script.sql](../sql/install/20_upgrade_apex_script.sql). In its labelled configuration block, replace NULL values for `l_schema`, `l_workspace` and `l_alias` with the exact uppercase names in single quotes; set `l_existing_app_id` to the existing positive numeric app ID. These values are non-secret. Keep credentials and model configuration out of the file. Run the complete file, including its final slash, with **Run Script (F5)**.

Both forms retain authenticated-owner, alias, existing-app and full-schema guards. Unfilled NULL targets fail before import. Use the upgrade wrapper, not a new-app allocator, and confirm the app ID is unchanged. Generating a wrapper does not establish native acceptance. The [requirements record](../db/verification/release-v2.3-paths-validation.json) identifies the supported route; matching external evidence must identify the execution forms actually tested.

If execution is uncertain, inspect the existing app, activity and status using [recovery guidance](deployment-recovery.md#worksheet-application-import-or-bind-prompt-delay) before retrying. Changing the submission form does not require repeating completed schema work, loading data or registering components again. Do not run both forms as separate upgrades.

The SQL app-definition route does not run a second Supporting Objects installation. Next run generated [03_bind_deployment_owner.sql](../sql/install/03_bind_deployment_owner.sql) as the owner with the actual app ID/workspace, using Run Statement for its complete block. Expect READY_FOR_SETUP or the exact-existing-binding ALREADY_VERIFIED result. See [binding and readiness](deployment-setup.md#sql-first-owner-binding).

## 4. Complete only missing readiness

Retain the existing network, credential/profile, collection and conversation registrations. Verify or create the separate native APEX workspace-administrator installer using [account preparation](apex-led-administrator-preparation.md#3-create-the-workspace-and-accounts), without changing learner accounts.

Sign into the **installed runtime app** as that installer and open [Deployment setup](deployment-setup.md#apex-guided-setup). Refresh readiness first. Retain a suitable existing credential and model configuration. If Model connection test is not READY, explicitly use **Test model connection once**; an older manual greeting is not the setup receipt. Use **Prepare conversation components** only when the registration check is missing, reviewing conflicting names rather than deleting them.

If learning is paused, choose **Enable learning** deliberately once all six checks are READY. If the app already reports **Ready for learners**, retain that state without another setup operation. Upgrading alone is no reason to save profiles, repeat model calls or reload a ready collection. The [owner SQL API](deployment-setup.md#sql-first-final-readiness) is an optional headless/diagnostic alternative, not duplicate work. Local embedding search remains optional; keyword fallback is valid when its model is unavailable.

## 5. Verify preserved work, Journal and reflections

Sign in as the original learner, reopen the saved context and conversation, then open **Journal**. Follow the [Journal check](../labs/my-contexts/my-contexts.md#task-6-review-one-conversation-in-journal) to reopen the original saved answer's evidence without asking again. Confirm its historical revision/collection. If Journal is missing, stop acceptance and have the installer check the package/export mismatch; do not recreate conversations or repeat questions.

Follow the [optional reflection task](../labs/my-contexts/my-contexts.md#task-7-record-an-optional-reflection-on-one-answer) beside the original saved answer: save your interpretation, edit it as a new version and reopen both current and earlier wording. The answer, recorded evidence and context adoption must remain unchanged. Keep these deliberate new test records separate from the original preservation baseline.

Compare the selected saved rows and graphs with the baseline. Report any new login attachment separately rather than claiming every table is unchanged. Check normal navigation and setup restrictions, keeping learners out if required checks fail. Record exact artifacts, preserved-work scope and actual route result. A successful import alone is not package acceptance, and restoring only an old app definition cannot reverse database changes.
