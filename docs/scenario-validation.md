# Release validation status

## v2.3.0 requirements and matching acceptance evidence

The packaged [v2.3 requirements record](../db/verification/release-v2.3-paths-validation.json) identifies the supported capabilities, route families and upgrade origin. In the explicit-input distribution it is immutable build input, not observed passes or publication approval. For the exact package, obtain the acceptance record and limits from its publisher or facilitator. Use the source commit and artifact hashes in the package manifest/provenance to identify it. A branch update, displayed version or requirements file alone is not acceptance. Do not edit a packaged requirements file to record a new result.

For a release-branch distribution, use the [release commit history](https://github.com/jlowe000/knowledge-context-graph-hol/commits/release/) to locate the exact distribution commit you obtained. Its publication message should identify the accepted candidate/source and give a concise route-result summary and limits. Match that identity to the package manifest/provenance before relying on the summary; a newer branch head or an older successful release is not evidence for different bytes. A new GitHub Release or tag is not assumed. If the identity or results are missing, follow [Need Help](../labs/need-help/need-help.md) and ask the publisher or facilitator, or raise a non-secret [repository issue](https://github.com/jlowe000/knowledge-context-graph-hol/issues). Keep private targets, credentials and raw learner data out of public reports.

| Required route | Supported starting point | Evidence needed for the exact package |
| --- | --- | --- |
| APEX-led clean | Empty prepared owner/workspace | Actual ZIP import, Supporting Objects Install, setup/readiness and learner checks |
| APEX-led upgrade | Populated published v2.2.0 | Same-app replacement, Supporting Objects Upgrade, readiness and preserved work |
| SQL-first clean | Empty prepared password-enabled owner or separately authorised owner SQL client | Schema/app/binding transport, setup/readiness and learner checks, identifying the actual client and complete-file or numbered-parts form |
| SQL-first upgrade | Populated published v2.2.0 | Same-ID upgrade, readiness, repeat behavior and preserved work, identifying the actual client and execution form |

Each route must expose Journal and **Reflection and history** from the installed application. Check saved-answer evidence reopening without a new model request and optional reflection save/edit/reopen with immutable earlier versions. Compare original answers, evidence, adopted context and the stated saved-work baseline. Shared learner checks cover ordinary navigation, optional skip, empty/history states, keyboard/focus, inert text, another account's denied access and safe recovery. These finite checks are distinct from human learning, performance or accessibility certification.

The v2.3 source feature has prior native and authenticated checks, but those do not establish installation of new distribution bytes. The earlier large single-block SQL-first installer failed with `ORA-04036`. A later successful source Liquibase installation did not turn that attempt into a pass. The successor packaged transport needs its own observed clean/upgrade results. SQLcl execution does not prove the Database Actions UI, and native payload execution does not prove an App Builder wizard's completion.

Keep package generation, observed installation, product use and publication authority separate. Any assisted recovery must retain its original failure and exact final verification rather than being described as uninterrupted success. Current v2.3 live route results are supplied separately; the historical results below retain their own versions and artifact scope.

## Historical version 2.2.0 observations: 4 December 2026

As of **4 December 2026**, all four functional installation routes had recorded passing results within the limits below for the artifacts identified in the [historical v2.2 path record](https://github.com/jlowe000/knowledge-context-graph-hol/blob/v2.2.0/db/verification/release-v2.2-paths-validation.json). At that checkpoint publication approval had not yet been granted; subsequent publication does not broaden the observed testing scope. These dated results do not accept a newly generated package, every installation UI path or human learning. The historical account below is retained separately from this package's requirements and external acceptance.

| Route | Starting point | Historical result | Execution and limit |
| --- | --- | --- | --- |
| APEX-led clean | Empty prepared schema-only owner/workspace | Functional installation, guided setup and bounded learner checks passed with assisted reconciliation | Actual ZIP import and Supporting Objects dispatch; original terminal wizard completion was not observed |
| APEX-led upgrade | Populated published v2.1.0 | Same-app upgrade and bounded saved-work preservation passed with assisted reconciliation | Actual ZIP replacement and Supporting Objects upgrade, followed by one explicit re-enablement; terminal wizard success was not observed |
| SQL-first clean | Empty prepared password-enabled owner | Installation, setup and bounded learner checks passed | Numbered schema parts, full application script and owner binding executed through SQLcl; Database Actions walkthrough unverified |
| SQL-first upgrade | Populated published v2.1.0 | Same-app upgrade and bounded saved-work preservation passed | Numbered upgrade parts and full application script executed through SQLcl; Database Actions walkthrough unverified |

### APEX-led clean outcome and recovery limit

The exact learner ZIP was imported through App Builder into a verified empty target, and Supporting Objects Install was dispatched once. Its browser transport failed before the terminal completion presentation was captured. Facilitator inspection of native progress, all 124 completed migrations, physical schema, application assets and owner binding reconciled the completed installation effects. Guided setup and authenticated learner checks then passed. No SQL-first installation was substituted and no Supporting Objects replay was needed. This is a recovered functional installation result, with assisted reconciliation; the original wizard failure remains part of the evidence and does not become an uninterrupted UI pass.

### APEX-led upgrade, re-enablement and preservation

The populated upgrade began with the published v2.1.0 baseline and a saved synthetic context, conversation, answer and note. The matching ZIP replaced the same application through App Builder, and Supporting Objects Upgrade was submitted once. The browser timed out on its execution page before a terminal success presentation was observed. Native checks confirmed the completed upgrade: 124 exact migrations, the full physical schema, 16 matching assets, 11 pages, the owner binding and no invalid objects or compilation errors. No SQL-first upgrade was substituted. The original browser completion outcome remains unconfirmed; the consumed submission must not be repeated.

Supporting Objects intentionally left learning paused. The original six setup records and configuration/model-test hashes were preserved. One explicit **Enable learning** action restored learner access. Final checks confirmed maintenance off and the original six records plus one successful enablement record. Network, model configuration, model testing, conversation registration and collection loading were not repeated.

Authenticated verification passed two Journal reopens, preservation across sign-out/sign-in and denial of the other account's access to the selected conversation. The original saved-work capture remained byte-identical. Verification created no new context, activation, conversation, question or note. Login and conversation attachment can still write session or attachment state; these checks do not claim that every database row remained unchanged.

### SQLcl installation, upgrade and preservation

Clean installation completed the ordered schema parts, full verifier, new application import and owner binding. Native checks confirmed 124 exact migration records, 16 exact application assets, 11 pages and no invalid objects or compilation errors. The six setup operations completed, the model test matched the saved configuration and learning was enabled. One synthetic learner context and conversation were created with one question and one saved note.

The populated upgrade started from the published v2.1.0 baseline with 121 complete migrations. Its saved conversation was captured before the upgrade. The ordered upgrade reached 124 complete migrations, retained the same application ID, and preserved the six setup records and configuration/model-test hashes without repeating setup or model testing. Native postconditions passed. The original saved-work capture remained byte-identical after verification.

Both SQLcl routes passed authenticated checks for saved records, two Journal reopens, preservation across sign-out/sign-in and denial of the other account's access to the selected conversation. The upgrade verification performed zero new context creation, activation, conversation start, question or note operations. Login and conversation attachment can still write session or attachment state; this is not a claim that every database row remained unchanged. All temporary administrator proxy grants used for the SQLcl tests were revoked and their original access policies restored.

The actual application transport was the complete target-filled script, including its final slash. Exact forward/reverse comparison established only the designated nonsecret input substitutions: three for clean installation and four for upgrade. Native export and full-verifier bodies were unchanged. The alternative bind-based statement forms received executable-body equivalence review, not positive installation execution. The combined large schema files and the Database Actions learner walkthrough remain unverified. SQLcl success does not establish Worksheet upload, bind-dialog or Run Statement/Run Script behavior.

### Scope and remaining checks

Each completed route confirmed **Journal** in an owned conversation and reopened that conversation's saved answer evidence without generating another answer. The focused [Journal behavior checks](../labs/my-contexts/my-contexts.md#task-6-review-one-conversation-in-journal) retain their own scope for separate turn/note ordering, missing dates/pairings, pagination, empty/unavailable states and access restrictions; the installation smoke checks do not re-establish every behavior.

Exact historical package/native/source identities, actual execution forms, selected comparisons, failed attempts and remaining limits belong to the tagged historical path record. At the recorded checkpoint final package review was still required before package acceptance. The protected-installation comparisons passed within their recorded fingerprint scope. Prepared-environment results do not establish new-database provisioning, every public administrator template, first Java enablement/restart, universal preservation/isolation, query performance, accessibility or human learning. Local tests and native artifact generation are separate evidence.

Direct upgrade is from v2.1.0 only. Older installations use the [published bridges](installation-paths.md#choose-the-experience-and-starting-state) with matching versioned files. An installation result does not itself grant publication authority.

## Historical version 2.1.0 distribution

The [v2.1 path record](../db/verification/release-v2.1-paths-validation.json) records four independent prepared-environment runtime passes for its historical artifacts. That distribution was checked against its accepted runtime inventory and approved for local release preparation. That approval does not approve v2.2 or publish a GitHub branch/tag. These results came from the recorded deployment checks, not distribution generation or older release tests:

| Route | Required observation | Historical v2.1 status |
| --- | --- | --- |
| APEX-led clean | Actual ZIP/Supporting Objects installation, guided setup and learner evidence/persistence | Passed, prepared-environment core scope |
| APEX-led published-v2.0.0 upgrade | Same-app replacement/Supporting Objects upgrade, preserved work and historical reopening | Passed, prepared-environment core scope |
| SQL-first clean | Worksheet transport, ordered schema, new app, generated 03 binding, model-test/readiness/enablement and learner evidence | Passed, prepared-environment mixed-transport and bounded reviewer scope |
| SQL-first published-v2.0.0 upgrade | Ordered upgrade and same app ID, binding/readiness and preserved historical work | Passed, prepared-environment core scope |

The **historical v2.1 package's APEX-led core tests passed** against the exact ZIP and canonical schema hashes in its record. Clean installation completed all 121 migrations and six readiness checks, loaded 834 sources, 762 editorial-summary passages and three samples, then retained 27 bounded answer/evidence observer records across a new sign-in. The populated published-v2.0.0 upgrade retained the app ID, immediately preserved 44 rowsets and six metrics including all 96 original receipts, and retained 23 earlier answer/evidence records when the saved response was reopened. Reviewer browser checks covered an initially empty personal library, an owned sample copy and authenticated setup-page denial; upgrade reviewer search and explicit keyword fallback also passed. These observations do not establish universal account isolation, all attachment/runtime rows or provider billing. Delayed browser responses occurred; the upgrade's original request completed and a proposed retry was cancelled before Install.

SQL-first clean installation completed the ordered schema parts, standalone verifier, application import and owner binding through Worksheet. After a private credential correction, its successful model test and explicit enablement used genuine-owner SQLcl. This recorded mixed execution does not establish an all-Worksheet completion. The first personal question, Sources and lineage passed; after a new sign-in, the saved answer reopened and all 31 bounded answer/evidence observer records matched. Navigation and explicit keyword fallback passed. A separate reviewer began with an empty All-contexts list, saw only their own sample copy, found no result for the other learner's context and one for their own, navigated Sample Contexts to My Contexts, and was denied direct Deployment setup access. These are bounded browser checks, not universal account/API isolation or semantic-vector search. The path record identifies the exact tested literal-input installer variant.

The SQL-first upgrade completed its ordered schema parts and standalone verifier through Worksheet, the optional F5 same-ID app replacement and separate owner binding. Native checks confirmed 121 receipts, 28 program hashes and 11 app pages. The immediate preservation comparison passed for 44 original rowsets and six metrics, including all 96 original receipts and two native graphs with 30,150 triples. The retained-model test and explicit enablement passed in Worksheet. The original learner reopened the saved answer, Sources and lineage. Native comparison retained 23 original observer records and separately confirmed one response request, one model-start marker, two turns and one tool event; all five citations matched supplied evidence. Transport execution/derivation records are reviewed attestations; the builder checks packaged/source hashes independently but does not reopen private execution evidence.

The protected-build comparison passed for seven other installations: 302 exact marker lines with no allowed differences, within the original observers' scope. This is not a full database backup or universal preservation claim. All 78 local worksheet, authoring, release, portable-preparation and catalogue tests passed for that candidate. Its manifest/provenance and historical path record identify the accepted runtime inventory and committed dev source. Combined SQL installer transport was unverified, and positive public administrator provisioning remained outside those prepared-environment passes.

Earlier **r13 APEX-led** testing separately passed prepared-environment clean and populated-upgrade paths, bounded credential creation/privacy, replay/concurrency/recovery, reviewer isolation and explicit keyword fallback. Those results retain their exact earlier artifact/target scope; they do not automatically validate newly curated neutral preparation scripts or the SQL-first no-Supporting export route.

New-database provisioning, first Java activation/restart, every interruption mode and universal audit/request-log protection remain outside these prepared-environment results. Finite canary/pattern checks are not a guarantee about every unknown secret or logging system. The known bare context-overview route after session loss has the My Contexts selection workaround.

The published v2.0.0 records below remain historical. The v2.1 evidence did not claim direct v1-to-v2.1 support. Use the [version-aware installation selector](installation-paths.md) for the current staged bridges. Keep each package hash, identity-preservation scope, observed attachment allowance and real model-call boundary explicit. No test result implies permission to promote or publish release.

## Version 2.0.0 distribution acceptance

The [release-path acceptance record](../db/verification/release-v2-paths-validation.json) records passed clean-installation and published-v1 migration rehearsals independently, including Worksheet transport, new/same-ID APEX import, preserved work and fresh-sign-in reopening. Candidate02 supplied the tested executable SQL; the supplied instructions incorporate its **Run Statement** correction without changing the import body. Native dev R7 tests and the engine export are supporting evidence, separate from those deployment rehearsals. The complete app includes My Contexts, local search and same-ID migration.

The rehearsals used isolated schemas on an existing database and one app account per route. New-database provisioning, two-account browser isolation and final permanent-delete confirmation are outside that acceptance. A changed package or deployment environment needs its own checks; package generation alone is not a native/model/browser pass. The dated records retain their original source versions, failures, corrections and scope.

## Historical v1 and expanded-dataset evidence

The dated results below retain their original scope; their package-by-package assumptions are not current v2 installation instructions.

## Existing application evidence

The dev original-passage version was fully torn down (retaining JAVAVM), rebuilt on the temporary ADB Serverless instance and browser-tested through 23 November with APEX 26.1.6. Real model answers, native graph paths, context refinement, saved observations, per-response Sources/Answer lineage, historical persistence after reload and narrow-screen interaction were exercised. The native OWL before/after exercise also passed. These are supporting implementation results; they do not replace acceptance of the release summary dataset. Detailed records remain on dev.

## Summary release

This distribution uses attributed editorial summaries with distinct IDs/hashes, including selected passages from the expanded research. It includes a prebuilt dataset loader and Worksheet APEX installer. Build checks verify the publication allowlist, relative documentation links, generated SQL, graph/source/context integrity, native-query selection against RDFLib and manifest hashes. These are local checks, not a native Oracle database or inference pass.

## Historical v1 native acceptance checklist

1. Follow the beginner route on a fresh approved ADB Serverless database using only release files.
2. As KCV_LAB run [verify_worksheet.sql](../integration-test/verify_worksheet.sql) and [verify_scenario_native.sql](../integration-test/verify_scenario_native.sql). Inspect PASS and USER_ERRORS. These native checks make no model inference request.
3. Deploy the supplied installer, sign in as KCV_USER and complete Alex's question, Sources and Answer lineage inspection, topic removal, another question and observation save. Check summary labels and IDs; answers must preserve roadmap/availability limits.
4. Reload and verify the historical answer retains its original evidence while the new answer uses the refined context. Check Casey retains both overview and regional disclaimer pages. Record actual versions and observed results.
5. Capture the remaining platform screenshots and have a first-time ADB learner complete the documented path. Review accessibility and a second user's isolation on the target separately.

No new cloud database or model call is implied by packaging this release. The optional OWL/extraction exercises are not part of the main acceptance result.


## Acceptance of the learning experiences

The app-user route assumes a facilitator-provided URL/login and does not require deployment work. The developer-learning route follows the data/model, SPARQL evidence tool, supplied scenario API and APEX deployment artifacts. These new learning-path documents have packaging/link checks; they still need a first-time reader walkthrough against the release summary dataset. The build-your-own adaptation journey is documented separately on dev.

## Public catalogue expansion: 23 November 2026

Anonymous source checks and the explicit [public-source classification rules](../references/public-source-policy.json) govern the distributable corpus. The graph includes references admitted by verification or manual public classification. Readable added research supplies locally extracted passages on dev and selected attributed editorial summaries on release; items without supplied text remain discovery nodes. S05 and S07 are retained following explicit user review of their public event editions and template footers. Detailed source conflicts remain outside the public repository. The [catalogue guide](public-research-catalog.md) explains the evidence boundary and includes SQL/SPARQL queries.

Local tests cover catalogue node/URL/version integrity, absence of fabricated passages, original Alex source priority and retention of Casey's S10 qualifications alongside additional matches, prepared SQL, public-reference scans and release manifest hashes. The chatbot API limits its topic selector and source list to versions with passages. The expanded summary dataset later passed the native GitHub and real-model/browser acceptance recorded below. The earlier model/browser results describe the earlier sample only.

The expanded Worksheet loader uses bounded PL/SQL batches, progress messages and guarded graph activation. Local generation/parsing checks do not establish native compilation or completion in Database Actions; include that check in acceptance. At the content-build stage, the application export still needed a separate explorer.js update. The export has since been regenerated with the non-PDF display and versioned assets; new imports include those changes directly.

Manual public classification does not turn a failed access test into a success. Catalogue-only references with unverified access retain their error, decision rule and a clearly labelled metadata hash; they do not supply chatbot evidence. Conflict decisions and the separate `to_be_reviewed` array stay outside the Git repositories.


## Content pipeline acceptance: 23 November 2026

All 825 added references were attempted. Dev contains 17,099 passages in total; release contains 762 attributed summaries across 754 sources. The other 80 release references remain catalogue only. The full 49-test suite passed, followed by three new Worksheet-part tests and a repeat of release validation: 52 distinct local tests passed. The six release SQL parts are each below 2 MB and reproduce the complete loader's SQL units exactly. Source hashes, actual locators, graph-scoped retrieval eligibility and publication separation are checked locally.

See the [content-build validation record](../references/content-pipeline-validation.json) and [ingestion coverage](../references/content-ingestion-checks.json). No deployment occurred during that content build. Subsequent native GitHub loading and queries passed as recorded below. The application export was subsequently regenerated; that packaging step alone is not a model or browser pass. Fallback SQL-batch execution and live acceptance are recorded separately from the original content build.

## GitHub summary-dataset native acceptance: 23 November 2026

The summary package passed native SQL acceptance on the existing temporary ADB Serverless instance using published dev code/data commit `6eb868ee732f0ca3a0d8a6f9e68f838590d77b47`. The [sanitized run record](../references/github-dataset-validation.json) pins manifest SHA-256 `dae8efdcd9e99874c8dfc3d9a3ccaf4a861f76b3b5442f71f075a6d9b64ef8ad` and distinguishes that tested commit from later documentation-only commits.

The importer, source tools, scenario and APEX backend packages compiled without errors. The GitHub load installed 834 sources, 762 passages, three contexts and 30,144 triples in an observed 9.528 seconds. The new graph was activated and its predecessor preserved. The four supplied native scripts passed: GitHub reuse/rejection/retry, source-packet graph scope, Worksheet evidence and scenario refinement. A competing session was rejected while the importer lock was held, and the final retry after lock release succeeded with `REUSED_READY_GRAPH`. One failed run-log entry is intentional: the wrong-hash test returned `-20070` at `FETCHING_MANIFEST` without changing the active graph.

JAVAVM was VALID, DBMS_CRYPTO/DBMS_LOCK execution grants were applied, and the download needed no network ACL changes with ROUTE_OUTBOUND_CONNECTIONS unset. The database reported version 23.26.4.1.0 and APEX 26.1.6. Version inspection is not a UI test. No GenAI inference or browser flow was run with this expanded summary dataset. Interrupted loading, fallback SQL batches, the fresh learner deployment and execution from a promoted release commit remain untested in this acceptance. This result does not itself promote or push release.

## Expanded summaries: real-model and APEX acceptance: 23 November 2026

The subsequent [sanitized acceptance record](../references/expanded-ui-validation.json) identifies the tested export, JavaScript, CSS, provenance package and dataset manifest by SHA-256, with text line endings normalized to match Git. Four real model calls completed: one native Casey question and three signed-in application answers. This run used the existing temporary Serverless instance and did not promote release.

The regenerated engine export installed successfully and includes non-PDF evidence labels and versioned assets. Alex's first answer used S02/S03/S06; clarifying the objective preserved the selection, then removing Graph capabilities replaced S06 with S08. Both answers had six matched citations and one captured evidence tool call. A full reload retained the refined context and all four chat turns; the original explanation still showed S06 while the refined one showed S08.

Casey's added Healthcare focus returned six passages across S10, R0046, R0528, R0546 and R0691. The answer cited S10/R0546/R0691 and preserved Australian-availability uncertainty and the distinction between projected savings and reported operational changes. Non-PDF locator labels and long-label wrapping worked; R0691 opened publicly without a login and retained the expected-savings qualification.

Live answers exposed two citation-object forms that the earlier parser did not fully recognize. Parser `4-explicit-citation-ids` accepts bounded explicit ID fields without harvesting unrelated values. Re-reading the same saved native and browser Casey answers produced PARSED with four matched citations each, without replacing either model answer. The reloaded browser popup showed four cited passage cards, two returned-but-not-cited cards and six editorial-summary labels, with no null PDF-page labels or partial-parse notice.

Final database checks found three completed application responses with one captured tool call each, no extra model calls from opening explanations, one applied objective change, one topic removal, one topic addition and one source-check observation tied to the current revision. The active base graph was unchanged; no compilation or browser-console errors remained. Five local release-packaging tests and four isolated Oracle/APEX component suites also passed.

This is a targeted acceptance, not an exhaustive test of all 834 sources or model responses. Live isolation with a second signed-in user, a formal accessibility audit, interrupted loading, fallback SQL batches, a fresh learner deployment and execution from a promoted release commit remain separate checks.
