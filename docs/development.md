# Development environment: dev branch

Use dev when building your own adaptation of the collection or contributing implementation changes. Start with [Build your own version](build-your-own.md) for the learning journey, then use this page for its environment and build commands. Release has separate experiences for end users and developers learning the supplied collection; neither requires this authoring setup. This page is not shipped on release.

## Current source and historical releases

The **2.3.0 development source candidate** adds [optional saved-answer reflections](my-contexts-manual-test.md#add-a-reflection-to-a-saved-answer), immutable edit history and context-lifecycle coverage. Use the [API contract](my-contexts-api.md#optional-answer-reflections-and-version-history), [132-step migration contract](database-migrations.md) and local checks below. Isolated SQLcl/Liquibase clean installation, upgrade preservation and repeat update passed, alongside scoped native reflection and selected authenticated APEX checks. The [verification summary](my-contexts-api.md#validation) distinguishes retained checks of unchanged paths from later corrected-client checks. App Builder ZIP installation, Database Actions UI transport, performance and human comprehension remain unverified. Local checks alone do not establish native or authenticated outcomes.

The published learner release remains **2.2.0**, including Journal. Follow the [release entry point](../README.md#development-branch) for its tested artifacts and [release pipeline](release-pipeline.md) for version-specific packaging. The current pipeline has no 2.3.0 distribution profile; changing `VERSION` does not create one. Matching native artifacts and separate route acceptance are required before a future learner package.

**Historical 2.1.0:** the [four-route record](../db/verification/release-v2.1-paths-validation.json) retains APEX-led and SQL-first clean/upgrade results, including the mixed Worksheet/genuine-owner SQLcl clean scope and preserved saved-answer/evidence checks. Those results and the retained exports do not certify the reflection source or authorize a new publication.

Historical v2.0.0 R7 added local hybrid search over owned saved contexts and objective previews. Its [native upgrade/repeat, search regressions and scoped browser checks passed](../db/verification/context-search-validation.json) for the then-current nine-page application. Current 2.3.0 source requires the full [migration contract](database-migrations.md) and [owner-binding/readiness step](deployment-owner-binding.md); R7 alone is insufficient. Local search retains its separate [model setup](context-search.md). The [R5 deletion record](../db/verification/context-delete-validation.json) retains successful native tests and browser review/Cancel, with permanent-delete browser confirmation still pending.

The `v1.0.0` tag retains the original baseline. Historical numbered-build [fresh deployment and retirement](dev-build-lifecycle.md#validation-scope) passed with native model/browser checks and protected-data comparisons. The separate [SQL-first clean and migration rehearsals](../db/verification/release-v2-paths-validation.json) also passed within their recorded scope. Earlier [fresh](../db/verification/fresh-dev-validation.json) and [R4](../db/verification/c3-r4-validation.json) records remain historical evidence. Further learning-loop work and Explorer evaluation remain outside the reflection increment.

Use the [implementation plan](my-contexts-implementation-plan.md), [context API contract](my-contexts-api.md), [migration workflow](database-migrations.md) and [APEXlang authoring guide](apexlang-development.md) for the new development route. The [private SQLcl connection guide](dev-connection-setup.md) prepares isolated native tests without sharing credentials. SQLcl/Liquibase manages new database development; native pages are maintained directly in `.apx` files. Existing Python utilities continue to prepare content and generate/check artifacts.

For a separate fresh deployment, use [Fresh v2 dev deployment](fresh-dev-deployment.md). Select the owner/workspace, connection and app identity using the [named deployment parameters](deployment-parameters.md). Derive the major from `VERSION` and allocate a separate unused build number. The [build lifecycle](dev-build-lifecycle.md) covers in-place upgrades, independent replacement builds, private recovery material, exact-target retirement and local cleanup. `KCV_USER` is scoped to its APEX workspace; reusing the username does not transfer personal contexts to another build.

The release builder and app installer require a matching native engine import/export receipt and reject missing or stale source/export hashes. The retained [receipt](../apex/export-validation.json) identifies only its recorded native export and source/version; it is not a matching 2.3.0 export, and offline compiler and local unit-test results alone cannot supply it. Deployment acceptance and release promotion are separate decisions. Updating dev deployment documentation leaves release unchanged.

After installing the development app through the [v2 deployment sequence](../apex/README.md#deploy-the-v2-dev-candidate), use the [personal journey walkthrough](my-contexts-draft-walkthrough.md) and [manual candidate review](my-contexts-manual-test.md) to exercise drafts, activation, saved conversations, refinement and evidence. Use migrations for the schema; the older raw-schema beginner and upgrade guides apply to a published v1 checkout.

The [C3 validation record](../references/my-contexts-c3-validation.json) separates that earlier candidate's native, model and browser evidence from outstanding checks. The earlier [C2 validation record](../references/my-contexts-c2-validation.json) remains the historical record for the draft library, including account recreation and draft reopening; it does not certify the later personal journey.

After schema migrations and app import, use the [owner-binding and app setup flow](deployment-owner-binding.md) for normal credential/profile configuration. SQLcl remains the DEV-led schema tool; model access is entered through Deployment setup using a separate native workspace-administrator installer account. Manual owner SQL is retained for explicitly chosen headless/diagnostic work.

## Requirements

- Oracle Linux/Bash and Python 3.11+ (default python3.12).
- Git and internet access to the pinned public PDFs and Python package index.
- For native testing: a separate approved ADB Serverless 26ai instance with Java/RDF, Select AI and compatible APEX; use the documented private credentials.
- For v2 schema/UI development: local Java and SQLcl/Liquibase with APEXlang tooling. The [Bash launcher](dev-connection-setup.md) reuses compatible installations or downloads missing Java/SQLcl; no container is required. Earlier native acceptance used SQLcl 26.2.1.209.2118 with Java 21.0.12.1 on Oracle Linux 8.10. Verify the actual tool versions and target APEX compatibility before import. Do not hand-edit the generated SQL export.

## Script conventions

All shell launchers use Bash: invoke them as `bash scripts/<name>.sh` from the repository root in Oracle Linux. The same convention applies on a laptop and an OCI host. The SQLcl launcher additionally supports Git Bash on Windows for a native local client, documented in [private connection setup](dev-connection-setup.md). This does not change the Oracle Linux requirement for the full authoring pipeline. There is no PowerShell launcher to maintain alongside it.

| Script | Purpose |
| --- | --- |
| `scripts/check_environment.sh` | Check the Oracle Linux/Bash and Python prerequisites. |
| `scripts/bootstrap.sh` | Prepare the Python build environment. |
| `scripts/build_artifacts.sh` | Build and check the authoring data/artifacts. |
| `scripts/open_dev_sqlcl.sh` | Prepare missing local Java/SQLcl and open SQLcl without logging in; use it for the dev Liquibase/APEXlang workflow. |
| `scripts/setup_serverless.sh` | Legacy direct-driver helper; v2 schema creation is blocked in favour of migrations. |

Python `.py` files remain build/data utilities called from this Bash environment. Database objects and operations remain SQL/PLSQL. App learners use the deployed application and need neither SQL Worksheet nor deployment tools. The separate SQL-first deployment route uses the owner's Worksheet and requires none of these shell launchers.

## Check reflection source locally

Run these checks from the source checkout using its Python environment and Node.js. They use local/synthetic inputs and make no database or model call:

```bash
node tests/test_explorer_reflections.js
node tests/test_explorer_trace.js
node tests/test_explorer_journal.js
python -m unittest discover -s tests -p test_reflections.py -v
python -m unittest discover -s tests -p test_migrations.py -v
python -m unittest discover -s tests -p test_evidence_ui.py -v
python -m unittest discover -s tests -p test_apex_authoring.py -v
python scripts/build_database_installers.py --check
python scripts/build_apex.py --check
python scripts/sync_doc_snippets.py --check
```

The reflection checks exercise or inspect the save/history contract, scoped client state, immutable versions, exact retry/conflict handling and deletion coverage. The existing checks cover Journal/trace behavior, migration history and maintained/generated consistency. Record the exact inputs, results and limits; a command listed here is not a passing receipt.

Maintain the dialog in `apex/application/pages/p00001-home.apx`, client behavior in `apex/explorer.js` and styling in `apex/explorer.css`. `scripts/build_apex.py` synchronizes generated shared static files; edit maintained source first. Reflection SQL lives in `sql/extensions/26_reflection_objects.sql` and `27_reflection_api.sql`, with dependent dispatch and deletion bodies. Add immutable migration payloads through [the migration workflow](database-migrations.md), preserving all 124 earlier steps.

`integration-test/verify_reflections.sql` is a native harness, not a local check or a passing receipt by itself. Its corrected synthetic fixture passed isolated native verification. It requires explicit disposable-fixture opt-in and an authorized isolated database owner after installing 2.3.0, with the existing RDF network and learning admission ready. Inspect its owner guard, generated synthetic fixture scope and cleanup before running it; saves commit. It selects no connection and creates no model request or graph. Prefer SQLcl for native developer verification. Authenticated APEX checks and the separately executed two-session contention probe are distinct from this harness. The [verification summary](my-contexts-api.md#validation) records their finite coverage and limits; [the migration guide](database-migrations.md) identifies the tested SQLcl/Liquibase routes and failed single-block attempt. Human comprehension remains a separate, unverified assessment.

Keep transient receipts, synthetic fixture captures, native export staging and installer ZIPs in an owned work area outside the source checkout. Maintained source, tests, public docs and required generated source remain here. Never paste reflection text, private connections or credentials into public issues or logs. A later learner release remains a curated artifact distribution with its own APEX-led and Database Actions instructions and acceptance.

## Set up and check the original-source pipeline

1. Check out `dev`: `git switch dev`.
2. Run `bash scripts/bootstrap.sh`.
3. Run `bash scripts/build_artifacts.sh`. This verifies source hashes, extracts selected PDF text, builds RDF and runs checks.
4. Generate candidate app installers with `python scripts/build_apex_worksheet.py --mode new` or `--mode upgrade`, using the target options described in the [APEXlang guide](apexlang-development.md). A matching current-source engine receipt is required before generation; the resulting wrappers still need deployment testing. To reproduce the published v1 deployment, use the tagged baseline.
5. Keep `work/`, `.venv/`, local configuration and credentials ignored. Original PDFs and extracted text never belong in a public commit.

The `kcv/` package implements preparation and optional direct-database automation. `scripts/` contains developer/build utilities. `tests/` and `integration-test/` contain checks; mocks may be installed only in the isolated test schema. Learner database operations remain SQL/PLSQL.

## Build the curated release candidate

**Version boundary:** the commands and 2.1.0 gates in this section are retained compatibility guidance for that historical version. They are not a 2.3.0 packaging route. For current explicit-input packaging, follow [the release pipeline](release-pipeline.md) and its supported profiles; the reflection candidate has no published learner package.

Follow [Build the APEX application from source](apex-build-process.md) for the complete sequence: generate Supporting Objects, assemble the maintained application, perform native import/export in an isolated workspace, validate/package the ZIP, then build and test the consumer distribution. Native import/export is a build stage. Generated output can be outside `work/`; old staging folders are not source dependencies. The guide identifies the remaining manual orchestration and local editorial-provenance input.

The v2.1.0 package offers APEX-led and SQL-first clean/upgrade paths. Follow the [packaging plan](apex-led-release-packaging-plan.md) for the native export prerequisites and four-route acceptance boundary. Supply the reviewed ZIP, its public receipt and the matching local canonical Supporting Objects directory explicitly:

```bash
.venv/bin/python scripts/build_release.py \
--output work/release-package-candidate \
--apexlang-zip work/reviewed-apex/kcv-explorer.apx.zip \
--apexlang-receipt apex/apexlang-export-validation.json \
--apexlang-canonical work/reviewed-apex/supporting
```

Replace the example local input paths with the reviewed artifacts; never invent a positive receipt. The builder also verifies the matching native SQL export/receipt already under apex/. Use a new output directory each time; existing output is not overwritten. Keep source inputs unchanged during generation.

The default build accepts a recorded dirty candidate snapshot and pending [four-route record](../db/verification/release-v2.1-paths-validation.json); this is not acceptance or publication. The package contains public editorial summaries, a separate graph/load package, fallback SQL, both application transports and learner guides. PDF bodies, runtime data, credentials and private work remain excluded. Release templates live under release-docs/.

For v2.1.0 publication preparation, --prepare-publication requires clean committed dev, all four routes passed with exact accepted artifact/runtime hashes, no pending checks, explicit publication approval and both native UI versions matching VERSION. It uses the same three explicit input flags. The older --accepted-release-commit gate applies only to historical v2.0 publication corrections and is rejected for v2.1.0. Neither mode pushes, tags or reruns native tests.

Run the relevant source/package regressions, snippet and APEX synchronization checks, then inspect the output README, release-manifest.json and release-provenance.json. The new curated paths still require their own native/browser rehearsals; older r13 or original-passage evidence does not certify them. See [branch workflow](branch-workflow.md) before any authorised promotion.

Optional direct-driver setup remains a legacy diagnostic path and rejects raw schema creation on migration-managed installations. Use [database migrations](database-migrations.md) for schema changes; do not combine raw initialization with ordered migrations.

## Publish and test the GitHub dataset on dev

The dev branch includes the public summary package used to test the actual download path before release. Generate it from the project root in Oracle Linux:

```bash
.venv/bin/python scripts/build_github_dataset.py --output data/load --loader sql/install/10_load_github.sql
```

On a Windows development host, use `.venv/Scripts/python.exe` for the same command. The helper builds attributed summaries; it does not publish the raw extracted passages in `work/`. Review `data/load/manifest.json`, its JSON parts and the caller together. Their counts describe the summary package, while the normal dev `generated/build-report.json` can describe a larger extracted-passage authoring build.

After local validation and publication review, commit and push **dev**. Copy that full 40-character dev commit SHA into the generated caller and run it through the [GitHub load guide](github-dataset-load.md) on the approved temporary ADB Serverless instance. The caller's manifest hash is already filled in. Keep release unchanged while proving this candidate.

For current dev acceptance, follow the [migration workflow](database-migrations.md), load the pinned data, and run `integration-test/verify_worksheet.sql`, `verify_sample_journey_regression.sql` and `verify_personal_journey.sql` in the isolated test schema. The latter two remove only their own synthetic fixtures. Do not use the legacy `verify_scenario_native.sql` against a schema whose conversations must be preserved. Dataset changes also need `verify_source_packet_scope.sql` and `verify_github_dataset.sql`; review each script's prerequisites before execution. Model/expiry checks and signed-in application/evidence flows are separate acceptance steps in the [manual review](my-contexts-manual-test.md). Record outcomes against the tested commit or artifact hashes and manifest hash; local packaging tests do not establish native acceptance. Repeat affected checks after changes before promotion.

Historical v1 acceptance: the GitHub path and expanded summaries passed [native SQL acceptance](../references/github-dataset-validation.json) on 23 November 2026 at dev commit `6eb868ee732f0ca3a0d8a6f9e68f838590d77b47`, including that record's dataset/scenario tests and two-session lock exclusion. A later [real-model and APEX browser acceptance](../references/expanded-ui-validation.json) passed using the updated app export and citation parser, identified by artifact hashes. These records do not establish fresh v2 deployment or execution from a promoted v2 release. See the current candidate status above and [branch workflow](branch-workflow.md#maintainer-promotion).

For an explicitly requested reset of the dedicated disposable cloud lab, follow [dev reset and retest](dev-reset-and-retest.md). It verifies a project-free checkpoint and retains the one-way JAVAVM installation before rebuilding.

## Refresh the public research catalogue

The supplied catalogue is self-contained; the original research implementation is not a runtime or learner dependency. Maintainers with a research report can run:

```bash
.venv/bin/python scripts/import_public_research.py --report /path/to/download-report-data.json --audit-dir /path/outside-repo/public-access-audit
.venv/bin/python -m kcv.cli build
```

The importer uses records/references and the [public-source policy](../references/public-source-policy.json). The policy records the approved Oracle GitHub API, Helidon raw/repository and AI World session URL scopes. Matching references are classified **manually marked as public**, overriding earlier classification holds within those scopes. Forbidden destinations remain excluded, including redirect targets. Actual anonymous GET results are retained independently; manual classification does not manufacture an HTTP success or a content inspection.

Catalogue intake records bibliographic metadata and controlled facets. The separate [content pipeline](content-pipeline.md) now retrieves and chunks readable admitted content into ignored local files, then packages attributed editorial paraphrases for release. Authentication is never used. A matching reference whose body cannot be retrieved remains catalogue-only with its actual access result and, where applicable, a catalogue-metadata hash. No passage is inferred from a successful landing-page check alone.

The audit directory must be outside this repository. Its `public-release-conflicts.json` retains `conflicts`, `manually_marked_public` and `to_be_reviewed` arrays; unresolved records outside approved rules stay in the review array. Do not copy this private review artifact into either branch. `--resume` reuses successful checks; `--reuse-results` rebuilds metadata from saved outcomes without claiming a new verification date. Stable IDs are retained, changed hashes increment versions, and retired IDs are reserved. The public rules classify references; they do not transfer source copyright or licences.

After source review, rebuild the original passages if the curated PDF set changed, run tests, then build a new release directory. No new source body is silently converted into model evidence. See [catalogue learning steps](public-research-catalog.md).

Public classification also applies the catalogue-title condition for YouTube. Industry and third-party items outside approved scopes remain in the private `to_be_reviewed` array and are excluded from the generated graph/loader. The [catalogue guide](public-research-catalog.md#publisher-and-video-review-scope) describes the rule precedence and scope.
