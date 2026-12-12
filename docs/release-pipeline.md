# Build and publish a versioned distribution

Use the explicit-input release pipeline to assemble a learner package from a pinned source commit, verify it, then publish the accepted bytes. The `release` branch is a generated artifact distribution. It is never merged from `dev`.

This route keeps the installation payload separate from acceptance results and publication authority. Native SQL/APEX exports, canonical Supporting Objects and the editorial basis are declared inputs. The pipeline verifies these inputs; it does not create native exports, run installation tests or obtain publication approval.

## Choose the route and version

The [legacy packaging route](apex-led-release-packaging-plan.md) remains available with its existing tracked inputs and gates. The new route does not fall back to those native files, an embedded approval flag or an ignored editorial path. Historical generated exports and migration contracts still remain in dev for compatibility; this is not a blanket source-tree cleanup.

Use an exact version supported by [release_profiles.py](../scripts/release_profiles.py). A new version requires its own reviewed capabilities, upgrade origins, instructions and acceptance requirements. Changing `VERSION` alone cannot create that contract. The published v2.2.0 release already exists: do not use this workflow to replace its tag, files or assets. Synthetic tests can exercise that profile in disposable local repositories. The v2.3.0 profile retains APEX-led and SQL-first clean/upgrade routes and requires a populated v2.2.0 upgrade origin. It needs matching v2.3 native exports, canonical inputs, learner-documentation review and its own actual route evidence. Earlier versions use their published intermediate upgrades; no direct v2.1-to-v2.3 route is implied.

Use the documented project Python environment from [the build process](apex-build-process.md). Run the commands from the root of the reviewed tooling checkout containing `scripts/release_pipeline.py`. The `SOURCE` path separately selects the pinned published source to package; it need not be the tooling checkout or current directory. Commands below use the Oracle Linux shell with `python` resolved to that environment; replace the placeholder paths before running them. Keep inputs and mutable state outside source and candidate directories.

## Prepare explicit inputs

Create a local `kce.release-inputs/v1` record containing `product_version`, the source repository/commit/tree, the exact origin/ref to observe, and the required inputs below. Relative paths resolve from the record's directory. Local input paths are configuration and must not be published in assets.

| Input | Required identity and purpose |
| --- | --- |
| `native_sql` and `native_sql_receipt` | Definition-only app SQL and its source/version validation; v2.3 requires the portable derivative described below; SHA256 of each file |
| `apexlang_zip` and `apexlang_receipt` | Exact native App Builder ZIP and its matching validation; SHA256 of each file |
| `canonical` | Reviewed Supporting Objects directory and its manifest SHA256 |
| `editorial_basis` | Controlled summary-basis input and SHA256; its raw contents are not public distribution content |
| `documentation_review` | Independent review of every selected document destination and exact source/output hashes |
| `release_record` | Immutable `kce.release-requirements/v1` capabilities, route names and upgrade origins matching the selected profile |

For the current v2.3 package, retain the raw definition-only SQL and complete same-application APEXlang export privately with their native receipts. SQL-first packaging uses a purpose-specific derivative: it omits only the canonical generated upgrade-driver static asset, then applies the existing installation-context metadata edits. The complete reviewed APEX ZIP retains its Supporting Objects loader and driver. All 16 maintained runtime assets, other application components and the four SQL-first wrapper algorithms and target/context guards remain unchanged.

Run the curator from the reviewed tooling checkout, using the same canonical directory and complete ZIP that will be declared in the release inputs:

```bash
SOURCE='<published-source-checkout>'
CANONICAL='<reviewed-supporting-objects-directory>'
APEX_ZIP='<complete-reviewed-apex-zip>'
python scripts/curate_apex_sql.py \
  --raw '<private-raw.sql>' \
  --output '<new-portable.sql>' \
  --receipt '<new-derivation.json>' \
  --canonical "$CANONICAL" \
  --runtime-assets "$SOURCE/apex/application/shared-components/static-files" \
  --apexlang-zip "$APEX_ZIP"
```

Supply all three new input arguments together. They select `apex-sql-first-runtime/v1.0.0`, which composes the existing `apex-installation-context/v1` edits with the single verified omission. There is no arbitrary asset-exclusion option. The curator requires one dedicated native section with the expected registration, MIME type, sequential hex content and canonical driver bytes, length and SHA256. It checks the retained runtime assets against the maintained directory and complete ZIP. Missing, duplicate, mixed, malformed or mismatched sections are refused; do not trim exports, remove other assets or patch generated wrappers to force acceptance.

Use an LF native export and new output files; CRLF or mixed endings are refused. Supply the derived SQL as `native_sql` and include the generated record as `artifact_derivation` in its independently reviewed SQL receipt. The record binds raw and derived SQL hashes, canonical manifest/driver identity, complete ZIP, omitted-section hash/length and retained runtime assets without copying private environment defaults. The source/version receipt records the actual native pair and observations; curation is neither a fresh native export nor an import. Only the declared installer section and existing exporter-attribution/workspace/schema/alias edits may differ from raw SQL.

The legacy metadata-only mode, without the three arguments, remains for matching historical inputs that contain no generated driver. A legacy receipt cannot authorize the new omission or silently retain that driver in current SQL-first output. Release preparation and wrapper verification require the actual canonical and ZIP inputs for the new contract, not a self-reported asset name. The wrappers still set explicit application ID, workspace ID, project schema and alias before mutation. Learners use the same four SQL-first files or import the intact APEX ZIP; there is no separate asset upload. Curation and local package verification do not establish native compilation, installation or browser acceptance. A successful native parse, when separately performed, establishes compilation in its tested context only.

Use this shape for the inputs file, as enforced by [input validation](../kcv/release_pipeline.py); replace every angle-bracket token with the selected identity, local path or lowercase hexadecimal hash:

```json
{
  "schema": "kce.release-inputs/v1",
  "product_version": "<supported-product-version>",
  "source": {
    "repository": "<owner>/<repository>",
    "commit": "<full-source-commit>",
    "tree": "<full-source-tree>",
    "remote": "https://github.com/<owner>/<repository>.git",
    "ref": "refs/heads/dev"
  },
  "inputs": {
    "native_sql": {"path": "<native-sql-file>", "sha256": "<sha256>"},
    "native_sql_receipt": {"path": "<native-sql-receipt>", "sha256": "<sha256>"},
    "apexlang_zip": {"path": "<native-apex-zip>", "sha256": "<sha256>"},
    "apexlang_receipt": {"path": "<apex-zip-receipt>", "sha256": "<sha256>"},
    "canonical": {"path": "<supporting-objects-directory>", "manifest_sha256": "<manifest-sha256>"},
    "editorial_basis": {"path": "<controlled-editorial-basis>", "sha256": "<sha256>"},
    "documentation_review": {"path": "<independent-documentation-review>", "sha256": "<sha256>"},
    "release_record": {"path": "<immutable-release-requirements>", "sha256": "<sha256>"}
  }
}
```

The source checkout may be detached. Its HEAD/tree, index and tracked content must match the declared published source identity. The observed source ref is always `refs/heads/dev`; the supported network remote is the matching GitHub HTTPS URL. An absolute local repository path is available for disposable simulations. The pipeline observes the selected origin/ref and checks ancestry; a stale remote-tracking ref or a value written in JSON is not an observation. Reconcile any missing local ancestry object deliberately before retrying. The pipeline does not fetch into or repair a source checkout.

Source identity includes tracked source, not incidental untracked files or personal experiments. Declared inputs are verified before and after assembly. An invalid supplied path or hash is an error, not a reason to select a default file.

The documentation review uses `kce.release-documentation/v1`. Its complete `templates` map binds each selected destination to a tracked `release-docs/<destination>` or `release-docs/artifact-mode/<destination>` source path, a `source_sha256` and a rendered `output_sha256`. The latter directory supplies only explicitly reviewed overrides. Existing rendering rules still apply. A generated hash map is not independent review: `status: "passed"`, `pending_checks: []`, `lifecycle_neutral: true` and `requirements_links_are_not_acceptance: true` must reflect an actual review.

The immutable requirements record contains exactly `schema`, `product_version`, `capabilities`, `required_routes` and `upgrade_from`. Capabilities and route arrays must match the selected profile; `upgrade_from` is its version string or `null` (for example, `"2.1.0"` for the 2.2.0 profile). It contains no runtime result or approval. See [requirements and documentation validation](../kcv/release_inputs.py).

## Prepare and verify a candidate

```bash
SOURCE='<published-source-checkout>'
INPUTS='<private-inputs-file>'
CANDIDATE='<new-owned-candidate-directory>'
python scripts/release_pipeline.py prepare --source "$SOURCE" --inputs "$INPUTS" --output "$CANDIDATE" --allow-network-reads
python scripts/release_pipeline.py verify --candidate "$CANDIDATE"
```

Use a fresh output directory outside source, declared inputs and protected checkouts. `prepare` creates local artifacts only. Network observation is an explicit choice; it is not permission to push, upload, start a database or run a model. A failed/incomplete build must not be supplied to publication as a finished candidate.

A completed candidate contains:

| Path | Consumer and use |
| --- | --- |
| `candidate.json` | Immutable identity and inventory of the payload/assets |
| `payload/` | Exact generated learner distribution for the `release` branch |
| `assets/kcv-explorer-<version>.apx.zip` | Import intact through APEX App Builder |
| `assets/kcv-explorer-<version>-distribution.zip` | Extract for complete learner guides, SQL-first files and the matching app ZIP |
| `assets/kcv-explorer-<version>-provenance.json` | Source, tool and declared input identities without private local paths |
| `assets/kcv-explorer-<version>-SHA256SUMS.txt` | Checksums for the two ZIPs and provenance |

The standalone APEX ZIP is the exact verified native archive, not GitHub's automatic source archive. Archive repeatability applies to the same frozen inputs; it does not promise identical bytes from a fresh native APEX export on another engine run.

## Supply acceptance, authority and destination

Keep these records outside the frozen candidate. Editing them must not change the source, payload or assets.

| Record | What it establishes |
| --- | --- |
| `kce.release-acceptance/v1` | Product version/candidate digest, complete required route/origin results, relevant artifact hashes, reviewer/evidence references and limitations. Imported runtime evidence describes its original observations; preparation does not create a pass. Synthetic evidence is for the local test route only. |
| `kce.release-authority/v1` | The same candidate/version, exact repository/destination/tag/baseline, allowed distribution/tag/release/assets/finalize operations and a non-secret reference to the human's selected authority. A stored boolean is not a new grant of permission. |
| `kce.release-target/v1` | Exact Git/GitHub destination, expected release baseline, public commit/tag identity, release title/notes and an existing credential-provider handle. No token or password value. |

Each record has an exact field set. Keep all listed fields, including explicit `null` where specified; unrecognised fields are rejected. The enforced definitions are in [publication contracts](../kcv/release_publication.py).

| Record | Fields after `schema` |
| --- | --- |
| Acceptance | `product_version`, `candidate_sha256`, `evidence_kind`, `status`, `pending_checks`, `routes`, `upgrade_from`, `artifact_hashes`, `reviewer`, `evidence_refs`, `limits` |
| Authority | `product_version`, `candidate_sha256`, `destination_kind`, `repository`, `tag`, `expected_release_commit`, `allowed_operations`, `human_authorization_ref` |
| Target | `destination_kind`, `repository`, `git_remote`, `distribution_branch`, `tag`, `expected_release_commit`, `author_name`, `author_email`, `release_title`, `notes_file`, `credential_provider` |

Use the verified candidate digest and version throughout. Acceptance needs `status: "passed"`, `pending_checks: []`, every profile route mapped to `"passed"`, the profile's exact `upgrade_from` string or `null`, all four asset names/hashes, a reviewer and nonempty evidence-reference and limitations lists. GitHub publication requires `evidence_kind: "imported_runtime"`; `"synthetic"` is only for `destination_kind: "local-simulation"`. These fields report reviewed evidence; editing them does not create it.

The target uses `distribution_branch: "refs/heads/release"`, `tag: "v<product-version>"` and the observed full `expected_release_commit`; use `null` only when the selected distribution branch is genuinely absent. `repository` is `owner/name`. For `destination_kind: "github"`, `git_remote` must be the matching `https://github.com/owner/name` URL, optionally ending in `.git`. A local simulation instead uses an absolute local repository path and `credential_provider: null`. `notes_file` is an existing UTF-8 file, relative to the target record or absolute. Choose publication-eligible `author_name` and `author_email`, such as your configured GitHub noreply identity, because commit/tag metadata is public.

The only implemented REST credential provider is `env:NAME`: it names an environment variable already supplied privately to the invocation. Store the handle, never its value, in `credential_provider`; do not paste tokens into these JSON files or command history. Git transport authentication remains separate. Authority must repeat the target bindings, list exactly `distribution`, `tag`, `release`, `assets`, `finalize` in `allowed_operations`, and carry a non-secret `human_authorization_ref` for the selected human instruction.

Release notes should direct users to the acceptance evidence and limitations for the exact candidate. Review that evidence for publication eligibility; do not attach private raw logs or target configuration. The packaged current requirements JSON describes required routes, not actual results or approval. Historical acceptance records retain their original identities and scope.

## Plan, publish and resume

```bash
ACCEPTANCE='<matching-acceptance-file>'
AUTHORITY='<matching-human-authority-file>'
TARGET='<matching-destination-file>'
STATE='<new-dedicated-publication-state-directory>'
python scripts/release_pipeline.py plan --candidate "$CANDIDATE" --acceptance "$ACCEPTANCE" --authority "$AUTHORITY" --target "$TARGET" --state "$STATE" --allow-network-reads
```

`plan`, `verify`, and `publish` without `--execute` do not mutate a publisher. Without permitted remote observation, a remote state is **unobserved**, not assumed empty or ready. Review the plan's exact candidate, target, version, baseline and missing/conflicting steps before execution. The state path must be a new dedicated directory outside source, candidate and input trees, or the matching owned directory from this publication when resuming; an arbitrary existing folder is rejected.

The main pipeline emits one final JSON object on stdout for a parsed command; `--help` and argument errors use text output. Read `mode` and `result`: exit `0` means `verified` (preparation/verification), `preview` or `complete`; exit `2` means `not_observed` or `failed`. A successful preview has not published anything, and observed completion does not itself mean this invocation made changes. Neither an exit code nor a completed artifact/publication step establishes native installation or live application acceptance.

Only for a separately authorised publication with matching records:

```bash
python scripts/release_pipeline.py publish --candidate "$CANDIDATE" --acceptance "$ACCEPTANCE" --authority "$AUTHORITY" --target "$TARGET" --state "$STATE" --allow-network-reads --execute
```

**Branch-only distribution:** the current publisher requires authority for all five operations above. Do not use it when only an update of `release` is authorised. In that case, complete `prepare` and `verify`, independent artifact review and actual route acceptance, then have the source manager copy the exact accepted `payload/` into the distribution checkout and perform only the authorised branch commit/push against its freshly checked baseline. Include a concise, publication-reviewed acceptance summary, exact candidate/source identities and limitations in the distribution commit message, then verify the remote commit/tree. Keep raw receipts and private targets outside the package. Learners can match the package provenance to that exact commit in release history. Do not merge dev, invent tag/Release authority, or alter accepted runtime bytes during promotion. A later tag or GitHub Release is a separately selected publication action.

The publisher uses an invocation-owned checkout and exact payload tree. It performs normal ref updates, creates or reconciles the annotated tag, prepares a draft Release, uploads/verifies all four named assets, then finalizes. Git authentication uses the existing configured mechanism. REST credentials are resolved from the named provider only when needed, kept in memory and excluded from public output. No new credential store is created.

Resume with the same command and state directory. Observed Git/API/assets determine completion; the local journal alone does not. An already completed matching publication needs no mutation. A wrong baseline/tag, conflicting release notes, wrong asset bytes or unexpected asset set is an error. Do not delete or overwrite it to force a retry. An unknown mutation result must be reconciled before another request, and an unknown/stale local claim requires explicit review. These sequential Git/API operations are not an atomic cross-service transaction.

## Verification limits

This delivery increment implements the pipeline and its adapters with local/synthetic verification. Actual GitHub publication through the new adapter, fresh native exports and live installation/model/UI runs are not established by those tests. Existing v2.2.0 publication and its historical acceptance remain unchanged.
