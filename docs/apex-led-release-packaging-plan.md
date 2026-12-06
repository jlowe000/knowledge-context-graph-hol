# Package the APEX-led and SQL-first deployment experiences

**Current source version: v2.2.0; [learner release published](https://github.com/jlowe000/knowledge-context-graph-hol/releases/tag/v2.2.0).** Its [tagged acceptance record](https://github.com/jlowe000/knowledge-context-graph-hol/blob/v2.2.0/db/verification/release-v2.2-paths-validation.json) contains four passed functional clean/upgrade routes, the exact accepted runtime inventory and publication approval. Direct upgrade is from published v2.1.0 only. The [recorded limits](https://github.com/jlowe000/knowledge-context-graph-hol/blob/v2.2.0/docs/scenario-validation.md) distinguish assisted APEX-led reconciliation and SQLcl execution from the unverified terminal-wizard presentation and Database Actions walkthrough. This dev checkout's [local record](../db/verification/release-v2.2-paths-validation.json) retains candidate evidence and pre-publication approval metadata; see the [source/release distinction](branch-workflow.md#current-learner-release) and [target/origin matrix](branch-workflow.md#supported-packaging-contracts).

**For each new package assembly:** select reviewed matching native SQL, APEXlang ZIP, canonical Supporting Objects and truthful export receipts; independently review the selected learner templates and use their exact hashes. The published v2.2 package completed these gates. Local templates retain pre-publication wording for the Journal and [v2.1-to-v2.2 migration guide](../release-docs/docs/migrate-to-v2.2.md); do not substitute them for the tagged learner instructions. Historical v2.1 receipts cannot satisfy v2.2 matching checks. The builder rejects stale native inputs and unreviewed or changed templates. Do not relabel receipts or reuse approval for changed inputs. Earlier v2.1 results are retained [below](#historical-v210-runtime-acceptance).

## Explicit-input alternative

Use the [release pipeline](release-pipeline.md) when packaging from a pinned source and separately declared native/editorial/canonical inputs, with acceptance and publication authority outside the frozen payload. Its source-owned artifact-mode documentation overrides are separately reviewed. The legacy input/default route below remains supported; neither route's package generation establishes a new native or installation pass.

## Inputs and artifact boundaries

The [source build process](apex-build-process.md) explains how to generate these inputs without historical `work/` staging folders. Native application import/export is part of that build, followed by separate installation acceptance. Supporting Objects are generated from the tracked migration contract; output directories are configurable. A single end-to-end Bash orchestrator remains future work.

| Input | Requirement |
| --- | --- |
| VERSION and maintained apex/application source | Matching reviewed product version and source hash |
| apex/kcv-explorer.sql plus [SQL export receipt](../apex/export-validation.json) | Genuine native definition-only export; do not hand-edit generated SQL |
| Reviewed native APEXlang ZIP plus [ZIP receipt](../apex/apexlang-export-validation.json) | Exact archive bytes, native validation/provenance, source and canonical-manifest hashes |
| Reviewed canonical Supporting Objects directory | Local input matching the receipt and frozen migration chain; not distributed as a work directory |
| Public dataset and release-docs templates | Attributed summaries, approved pins and version-matched learner/deployment experiences; independently review the complete selected v2.2 template inventory and record exact hashes |
| [Selected four-route record](../db/verification/release-v2.2-paths-validation.json) | Four functional routes passed for the accepted candidate; use [tagged acceptance](https://github.com/jlowe000/knowledge-context-graph-hol/blob/v2.2.0/db/verification/release-v2.2-paths-validation.json) for published approval and exact artifacts. New inputs require matching evidence. |

The builder receives the ZIP and canonical directory explicitly; it does not search ignored work folders for whichever candidate is newest. Example paths below are placeholders for your reviewed local artifacts, not a command to synthesize a receipt or regenerate a different canonical tree.

## Build an unpromoted candidate

Once the prerequisite artifacts and learner templates are reviewed, run in the documented Oracle Linux/Bash development environment from a clean isolated source checkout, using a new output directory. The builder snapshots nonignored untracked files; do not point it at a checkout containing experiments or personal work, and do not move such work to make the checkout eligible. Keep the required editorial basis input available as described in the [build process](apex-build-process.md#current-automation-and-cleanup-boundaries).

```bash
.venv/bin/python scripts/build_release.py \
--output "$KCV_BUILD_ROOT/release-candidate" \
--apexlang-zip "$KCV_BUILD_ROOT/dist/kcv-explorer.apx.zip" \
--apexlang-receipt apex/apexlang-export-validation.json \
--apexlang-canonical "$KCV_BUILD_ROOT/supporting"
```

`KCV_BUILD_ROOT` is the new external build directory selected in the [build process](apex-build-process.md#1-select-source-tooling-and-a-new-output-directory). A candidate may use an uncommitted source snapshot and pending runtime routes; that does not waive the matching native-input or reviewed learner-template gates. Provenance records the state and labels the result unpromoted. Inputs must remain unchanged during generation. The builder refuses an existing output directory and rejects stale export/receipt/source/canonical relationships. Packaging neither connects to the database nor establishes deployment acceptance.

The output includes the exact APEXlang ZIP, definition-only SQL app export, SQL-first clean/upgrade parts and wrappers, generated owner binding, neutral preparation scripts, public summary data and consumer documentation. It excludes dev proxy bootstraps, development skills/tools and local private work. The historical v1 helpers are excluded. Follow the [supported upgrade origins](branch-workflow.md#supported-packaging-contracts); v2.2 accepts direct upgrade from v2.1, while older installations must complete the published intermediate bridges.

Inspect release-provenance.json, release-manifest.json, dataset pin/hash and the produced README. Run the focused release/package regression suites and link/privacy checks. A finite scan is not a universal secret-absence guarantee.

## Test four paths independently

The published v2.2 distribution completed these four functional routes within the limits shown. Successor candidates still require acceptance tied to their exact artifacts; a source version increment alone establishes none of these results.

| Route | Starting point | Required result | v2.2 status |
| --- | --- | --- | --- |
| APEX-led clean | New prepared empty owner/workspace | Actual ZIP import and Supporting Objects Install, private guided setup, learner evidence/persistence | Passed with assisted reconciliation; original terminal wizard completion unobserved |
| APEX-led upgrade | Populated published v2.1.0 app | Same-ID replacement and Supporting Objects Upgrade, readiness and preserved-work comparison | Passed with assisted reconciliation; original terminal wizard success unobserved |
| SQL-first clean | New password-enabled owner/Worksheet | Complete schema transport, new SQL app import, generated owner binding, model test, explicit enablement and learner checks | Passed through SQLcl; Database Actions walkthrough unverified |
| SQL-first upgrade | Populated published v2.1.0 app | Ordered upgrade and same app ID, binding/readiness, preserved graph/context/history and reopening | Passed through SQLcl; Database Actions walkthrough unverified |

After each route, confirm that Journal is present and reopens saved answers and evidence. A displayed version or readiness count cannot detect an old exported UI. If Journal is absent, stop acceptance and resolve the package/export mismatch; do not recreate conversations or repeat questions to hide it. Reuse deeper shared-artifact UX checks only with their exact scope recorded.

Record exact runtime/artifact hashes and actual outcomes in the selected four-route record. Preserve existing apps/data and JAVAVM. An APEXlang validation pass, a SQLcl export or an older package's success is not a substitute for any route. New provisioning/first Java activation and broader platform/audit limits remain explicit.

## Historical v2.1.0 runtime acceptance

The [v2.1 record](../db/verification/release-v2.1-paths-validation.json) retains four curated-package passes on prepared environments, the protected-build comparison and 78 local tests. On 28 November 2026, the user authorised local dev/release commits for that accepted package; that historical approval does not approve a v2.2 package or publication.

The v2.1 authored application and native application-only import/SQL/APEXlang exports had 11 pages and 16 maintained assets. Supporting Objects execution was disabled for the export rehearsal. Subsequent App Builder rehearsals passed clean installation and populated published-v2.0.0 upgrade with the 121-step contract. These results do not establish positive execution of the public administrator preparation templates, new-database provisioning or first Java enablement/restart. Earlier r13 evidence retains its separate scope.

| Route | Starting point | Required result | Historical v2.1 status |
| --- | --- | --- | --- |
| APEX-led clean | New prepared empty owner/workspace | Actual ZIP import and Supporting Objects Install, private guided setup, real learner evidence and persistence | Passed, prepared-environment core scope |
| APEX-led upgrade | Populated published v2.0.0 app | Same-ID replacement/Supporting Objects Upgrade, exact preserved-work scope, readiness and historical evidence reopen | Passed, prepared-environment core scope |
| SQL-first clean | New password-enabled owner/Worksheet | Complete schema transport, new SQL app import, generated 03 binding, setup model test, explicit enablement and learner checks | Passed, prepared-environment mixed-transport and bounded reviewer scope |
| SQL-first upgrade | Populated published v2.0.0 app | Ordered upgrade and same app ID, binding/readiness, preserved graph/context/history and reopening | Passed, prepared-environment core scope |

The clean APEX-led rehearsal retained 27 bounded answer/evidence observer records across a new sign-in. The upgrade immediately preserved 44 rowsets and six metrics, including all 96 published-v2 receipts, then retained 23 earlier answer/evidence records on reopening. These are the measured scopes, not universal row, attachment or provider-billing comparisons. The record pins the tested runtime and evidence hashes. Combined SQL installer transport remains unverified.

SQL-first clean installation completed the ordered schema parts, standalone verifier, app import and owner binding in Worksheet. After a private credential correction, the successful model test and explicit enablement used genuine-owner SQLcl; this is not an all-Worksheet completion claim. The first personal question, Sources and lineage passed, and 31 bounded answer/evidence records remained identical after a new sign-in and stored-answer reopening. Navigation and explicit keyword fallback passed. The separate reviewer began with an empty All-contexts list, saw only their own sample copy, found no result for the other learner's context and one for their own, navigated Sample Contexts to My Contexts, and was denied direct Deployment setup access. These browser checks do not establish universal account/API isolation or semantic-vector search. The record retains the exact literal-input installer variant.

The SQL-first upgrade completed its ordered schema parts and standalone verifier in Worksheet, then used the optional F5 wrapper for same-ID application replacement and the separate owner binding. Native verification confirmed 121 receipts, 28 program hashes and 11 app pages. Before readiness, 44 original rowsets and six metrics matched, including all 96 published receipt rows and two native graphs with 30,150 triples. The retained-model test and explicit enablement passed in Worksheet. The original learner reopened the saved answer, Sources and lineage; 23 original observer records remained unchanged, with four additional assertions confirming one response request, one model-start marker, two turns and one tool event. All five citations still matched supplied evidence. Transport execution/derivation records are reviewed attestations; the builder independently checks packaged/source hashes but does not reopen private execution evidence.

The protected-build comparison passed across seven existing installations with 302 exact marker lines and no allowed differences. It retains the original observers' bounded scope, including their attachment checks, and is not a full database backup or universal preservation claim. All 78 local worksheet, authoring, release, portable-preparation and catalogue tests passed for that candidate. The historical record retains the exact artifact relationships.

## Prepare publication only after acceptance and approval

The default build remains a candidate. For the APEX-led profiles, `--prepare-publication` additionally requires:

- A clean, committed dev source snapshot.
- The version-specific record marked passed, all four named routes passed with no pending checks, and explicit publication_approved.
- Exact agreement with the accepted runtime inventory and each route's recorded artifact hashes.
- Both native application's declared versions matching VERSION.

Use the same explicit ZIP/receipt/canonical flags with `--prepare-publication` and a new output directory. Do not use `--accepted-release-commit` for an APEX-led profile: that is the separate historical v2.0 publication-correction gate and is rejected here. The [tagged v2.2 record](https://github.com/jlowe000/knowledge-context-graph-hol/blob/v2.2.0/db/verification/release-v2.2-paths-validation.json) records the approved publication inputs. The local dev record remains a pre-publication candidate record; a successor publication still needs its own explicit approval and unchanged-input checks.

Changed runtime requires affected deployment acceptance against the changed artifacts; documentation-only regeneration still needs manifest/provenance review. Only the selected acceptance record is excluded from its own runtime inventory; historical records remain hash-covered. Keep the [v2.0 record](../db/verification/release-v2-paths-validation.json), [v2.1 record](../db/verification/release-v2.1-paths-validation.json) and [earlier r13 evidence](../db/verification/apex-led-candidate-validation.json) unchanged in historical scope. Publication packaging is local; it does not update release, push, tag or grant approval. Follow [branch promotion](branch-workflow.md#maintainer-promotion) only within the user's explicit authorisation: populate release from reviewed distribution output, never by merging dev.
