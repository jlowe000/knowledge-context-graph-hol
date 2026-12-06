# Branches and release control

| Branch | Audience | Contents |
| --- | --- | --- |
| `dev` | People building their own adaptation, contributors and maintainers | DEV-led experience: source/model/ontology/retrieval/UI changes, preparation/build tools, tests, a publishable summary package for native acceptance and a build-your-own journey |
| `release` | App users and technical learners deploying or understanding the supplied collection | Curated v2.2.0 APEX-led and OCI / DBA-led SQL-first clean/upgrade paths, app-use and developer-learning journeys, SQL APIs, model/ontology, prepared dataset and app |

The distinction is the intended learning outcome, not simply tooling or developer skill level. Release teaches using and understanding this supplied collection; dev teaches adapting its content, model and implementation into your own version. An app user can start in a hosted deployment without provisioning resources. A developer can study/query the collection on release without changing its build pipeline. See [build your own](build-your-own.md) for the adaptation journey.

The branches share an initial history. `release` is a distribution branch populated from reviewed build artifacts for a general audience. **Never merge dev, feature or integration branches into release.** Tools remain public and accessible by selecting `dev`. A branch does not restrict who can use already public code.

## Current learner release

The [three experiences](deployment-experiences.md) use these same two branches. **[v2.2.0 is published](https://github.com/jlowe000/knowledge-context-graph-hol/releases/tag/v2.2.0)** at release commit `eab111710ebe058e845d7c5468d4064873209b22`, identified by annotated tag `v2.2.0`. The verified uploaded [kcv-explorer.apx.zip](https://github.com/jlowe000/knowledge-context-graph-hol/releases/download/v2.2.0/kcv-explorer.apx.zip) is the APEX App Builder installer. GitHub's automatic [Source code (zip)](https://github.com/jlowe000/knowledge-context-graph-hol/archive/refs/tags/v2.2.0.zip) contains the complete tagged artifact distribution; it is not that installer ZIP. The [published acceptance record](https://github.com/jlowe000/knowledge-context-graph-hol/blob/v2.2.0/db/verification/release-v2.2-paths-validation.json) reports four passed functional installation routes within the [recorded limits](https://github.com/jlowe000/knowledge-context-graph-hol/blob/v2.2.0/docs/scenario-validation.md): APEX-led results used assisted reconciliation, and SQL-first execution used SQLcl; original APEX terminal-wizard presentation and the Database Actions walkthrough remain unverified.

This dev checkout retains its [pre-publication candidate record](../db/verification/release-v2.2-paths-validation.json) and `release-docs/` templates; their approval flag and wording are not the current publication status of the tagged artifacts. The released distribution's [provenance](https://github.com/jlowe000/knowledge-context-graph-hol/blob/v2.2.0/release-provenance.json) identifies the retained unpublished local publication-preparation source, a descendant of published dev `12210e136764c63dd455767c66cac864c4b818cf`. Use the tagged acceptance record for release approval and exact reviewed publication templates. Later builds still require review of their selected inputs and exact template hashes. The [v2.1.0](../db/verification/release-v2.1-paths-validation.json) and [v2.0.0](../db/verification/release-v2-paths-validation.json) results, [APEX-led implementation plan](apex-led-deployment-plan.md) and [earlier acceptance review](apex-led-acceptance-review.md) remain historical; a pass for one execution route does not certify another.

## Supported packaging contracts

The builder selects an exact version from [release_profiles.py](../scripts/release_profiles.py) before inspecting or staging source. Unsupported or malformed versions are rejected; changing `VERSION` alone cannot select another supported release.

| Target | Packaging capabilities | Direct populated-upgrade origin | Acceptance |
| --- | --- | --- | --- |
| `2.0.0` | Historical SQL-first distribution | Historical v1 bridge contract | [Historical v2.0 record](../db/verification/release-v2-paths-validation.json) |
| `2.1.0` | APEX-led and SQL-first | `2.0.0` | [Historical v2.1 record](../db/verification/release-v2.1-paths-validation.json) |
| `2.2.0` | APEX-led and SQL-first | `2.1.0` | [Published v2.2 acceptance](https://github.com/jlowe000/knowledge-context-graph-hol/blob/v2.2.0/db/verification/release-v2.2-paths-validation.json) |

An existing v2.0 installation must use the published v2.1 bridge before the v2.2 upgrade route. A v1 installation first uses its pinned published v2.0 bridge. These staged paths do not claim a direct v2.0-to-v2.2 or v1-to-v2.2 upgrade. Preserve existing work at each step; a fresh installation is not an upgrade recovery procedure.

The v2.2 source contract retains the coupled product/readiness model: `VERSION`, the database manifest target, the final migration version and the generated readiness target agree. Three append-only steps extend the 121 historical migrations to 124, ending at `2.2.0-release-ready`; the replacement deployment contract verifies the preceding 122-step backend checkpoint, and the full final verifier also checks the replacement body. A matching count alone is not readiness. The matching v2.2.0 native SQL export and APEXlang ZIP are included in the [published distribution](https://github.com/jlowe000/knowledge-context-graph-hol/tree/v2.2.0) and bound by its [acceptance record](https://github.com/jlowe000/knowledge-context-graph-hol/blob/v2.2.0/db/verification/release-v2.2-paths-validation.json). Historical v2.1.0 receipts retain their original scope; APEX terminal-wizard success remains unobserved. Recheck exact input and artifact identities before reusing this acceptance for later work.

## Explicit-input release pipeline

The [release pipeline](release-pipeline.md) provides a separate explicit-input route: pinned source, declared native/editorial inputs, reviewed documentation overrides, frozen assets and external acceptance/authority. Its guarded publisher code uses the accepted artifact tree; it never merges dev into release. The existing route below and historical v2.2 records remain intact. New adapter tests are local/synthetic; live publication through that adapter is not claimed.

## Maintainer promotion

1. Integrate reviewed source changes into dev. Begin release preparation by pinning the source, selected version/capabilities, upgrade origins and acceptance gaps; maintain implementation/tests and the separate app-use, developer-learning and deployment templates under `release-docs/`.
2. Obtain the matching native SQL export/receipt and APEXlang ZIP/receipt, plus its reviewed canonical Supporting Objects directory. Follow [the packaging plan](apex-led-release-packaging-plan.md); APEX-led profiles require explicit `--apexlang-zip`, `--apexlang-receipt` and `--apexlang-canonical` inputs. Use a new output directory and keep the source snapshot unchanged during generation. The builder snapshots nonignored untracked files, so use a clean isolated source checkout and keep experiments and personal work outside that build source.
3. Run contributor/package checks and inspect manifests, public summaries, loaders and consumer instructions. Keep PDFs, extracted bodies, private runtime data, credentials and ignored work excluded. The default build may record dirty inputs and pending acceptance; it remains an unpromoted candidate.
4. If public dataset bytes changed, publish reviewed dev data/caller together only when the user authorises the commit/push, then test the full immutable commit and matching manifest hash. If bytes are unchanged, retain the verified existing public pin. A local build or branch head is not a substitute for an available pinned dataset. Leave release unchanged during testing.
5. Rehearse all four curated-package routes independently on authorised isolated targets: APEX-led clean and populated upgrade, and SQL-first clean and populated upgrade. Use every origin promised by the selected profile: v2.2.0 uses published v2.1.0. Include actual transport, generated 03 binding where required, setup model test, explicit enablement, learner evidence/persistence and preserved-work comparison. For v2.2, also confirm Journal is present and reopens saved evidence after each route. Record exact runtime/artifact hashes and limits in the selected version's acceptance record.
6. Complete that record only from observed results. Older records and approvals retain their historical scope. Runtime changes need affected checks against the changed package. A successful local contract test, native export, package build or push is not route acceptance.
7. After acceptance and explicit publication approval, commit reviewed dev inputs and build with `--prepare-publication` plus the same three explicit APEXlang inputs into a new directory. APEX-led profiles require clean committed dev, four passed routes without pending checks, `publication_approved`, exact accepted runtime/route hashes and native UI versions matching `VERSION`. Only the active acceptance record is excluded from its own runtime inventory; historical records remain hash-covered. The builder records `prepared_for_publication` but does not push, tag or run database tests. The historical `--accepted-release-commit` gate is for v2.0 publication-only corrections; APEX-led profiles reject that option.
8. Only when authorised, populate the dedicated release checkout from the reviewed distribution output. Inspect the full staged artifact list, manifest/provenance, validation and licences before committing. Push/tag and remote branch settings require their own authorisation; the builder performs none of them.

Do not merge dev into release or merge release's distribution-file removals into dev. Port individual fixes on dev and regenerate. A release manifest hashes payload bytes; it is not a signature or a substitute for native acceptance. Keep a reviewed recovery path before changing a published distribution.

## Product versions and Git tags

Use **major.minor.patch**, with public annotated tags named `vMAJOR.MINOR.PATCH`. The published baseline is **v1.0.0**; My Contexts was delivered as **v2.0.0**, followed by **v2.1.0** APEX-led deployment and shared readiness gates. The published **v2.2.0** release adds the backward-compatible saved-conversation Journal. This project's policy explicitly permits a major increment for significant functional uplift as well as backward incompatibility; version numbers are not a substitute for compatibility notes.

| Increment | When to use it | Example |
| --- | --- | --- |
| Major | A backward-incompatible API, stored-data, behaviour or deployment contract; or a significant functional uplift that changes what users can do. Reset minor and patch to zero. | `v1.0.0` to `v2.0.0` for durable personal contexts and conversations. |
| Minor | A backward-compatible feature or meaningful extension within the current experience. Reset patch to zero. | `v2.0.0` to `v2.1.0` for an additional compatible learning capability. |
| Patch | Backward-compatible defect fixes, documentation corrections or maintenance with no new functional contract. | `v2.0.0` to `v2.0.1` for a corrected error message or installer defect. |

Classify each release by its highest-impact change. Routine source corrections can be patch changes; meaningful additional content coverage can be minor. A change to retrieval/data semantics must be assessed for compatibility rather than classified from the number of source files changed. Source editions, dataset hashes, schema migration IDs and APEX platform versions remain separately versioned.

My Contexts qualifies for `v2.0.0` because the user can maintain personal contexts and multiple durable conversations across sign-ins, beyond the supplied sample journeys. Native APEXlang authoring and Liquibase on dev accompany that uplift. The major number does not require us to break the existing HOL: retain its sample APIs/flows where feasible and provide tested, data-preserving upgrades. Document actual compatibility and unsupported downgrade paths separately.

### Baseline and tag targets

Public remote refs were checked on 24 November 2026. No tags were returned. At that check:

| Record | Commit | Planned role |
| --- | --- | --- |
| Published `release` | `83e3ecb64f417f6ef388df43ab9b102dddab2b71` | Exact target for the retrospective `v1.0.0` baseline tag. |
| Published `dev` | `cb4608c8b594d73e3908a63561cc963d386e52f8` | Corresponding development baseline; retain this source SHA in baseline provenance. |
| Subsequent `v2.0.0` release | `9597607c8cdd07b47893a92959bec9cb8f166829` | Published My Contexts release tagged on 25 November 2026; separate from the earlier baseline observation. |

On 24 November 2026, annotated tag `v1.0.0` was created and pushed. Its tag object is `aa60df23294503f2f0bb38c69a76c5ec6707e1fd` and its peeled commit was verified as `83e3ecb64f417f6ef388df43ab9b102dddab2b71`. The release branch stayed on that commit at that checkpoint. The later `v2.0.0` tag identifies the release commit above. Historical promotion approval does not authorise a new remote tag. Recheck remote tags before any separately authorised tagging operation and reject an existing name pointing to a different commit. Historical labels do not assert that new tests have run.

Git tags identify commits across the repository, not separate branch-local versions. `vX.Y.Z` identifies the curated **release** commit. Record the exact accepted **dev** source SHA in the release manifest/validation provenance instead of trying to apply the same tag to two different commits. Dev contributors can check out that source SHA to recover the matching tools and authoring sources.

Use annotated, immutable tags. Never move or force-push a published version tag; publish the next appropriate version for a correction. Work in progress is identified by its full commit SHA and marked as an unreleased target version. If candidate tags become useful, use distinct prerelease names such as `v2.0.0-rc.1`; these do not claim final acceptance.

### Historical v2.0.0 implementation and publication sequence

The sequence below records the v1-to-v2.0.0 release process. Use [Maintainer promotion](#maintainer-promotion) and the selected version's acceptance record for current preparation; do not recreate the existing v2.0.0 tag.

1. Record/tag the exact existing baseline when executing the tagging work. Creating or pushing tags is a separate Git operation; editing this policy does neither.
2. Implement version metadata in the dev source/build: one maintained product version, release notes, manifest source SHA, migration compatibility range and app artifact hash. Keep build/acceptance status explicit so `2.0.0` in candidate metadata cannot imply a published release.
3. Accept the dev implementation, generate the learner distribution and independently accept its fresh Worksheet installation and supported upgrade from `v1.0.0`. Confirm the same-ID APEX upgrade preserves owned contexts/history. Record the exact source/data/app hashes and supported compatibility.
4. Produce the reviewed release commit and verify its tree matches the accepted candidate. Create the annotated `v2.0.0` tag against that exact commit with upgrade/release notes, then publish the branch/tag through the normal controlled Git workflow.
5. Continue pinning the GitHub dataset loader to a full 40-character commit SHA plus the manifest hash. A convenient version tag does not replace the loader's existing integrity/reproducibility contract.

The GitHub importer and expanded summary dataset passed the [recorded native SQL acceptance](../references/github-dataset-validation.json) on 23 November 2026 at dev commit `6eb868ee732f0ca3a0d8a6f9e68f838590d77b47`, including the four supplied verification scripts and two-session lock exclusion. A subsequent [GenAI and signed-in APEX acceptance](../references/expanded-ui-validation.json) passed with the regenerated app export and corrected citation parser, identified by artifact hashes. Interrupted loading, a fresh learner deployment and execution from a promoted release commit remain separate checks. These results do not automatically promote or push release.
