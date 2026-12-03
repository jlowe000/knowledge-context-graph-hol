# Rootless Podman runner for Selenium Journal tests

This developer tool runs Selenium and Chromium in a disposable **rootless Podman** container. It separates scenario setup/capture from Conversation Journal verification. Setup creates synthetic test records and captures their identifiers; verification reopens the saved records without generating another answer or note. This developer/operator route is separate from learner installation, native SQL tests, model evaluation and instructional video production.

The launcher requires a rootless Podman server and runs the container as UID/GID `10001:10001`. These are separate checks: a non-root process inside a rootful container is not this supported route. Chromium keeps its sandbox. A container-specific [seccomp policy](../integration-test/selenium_runner/SECCOMP-PROVENANCE.md) permits the `chroot` operation Chromium needs for that sandbox; it does not change the global Podman policy, add capabilities or use unconfined seccomp. It uses the reviewed, pinned policy rather than automatically inheriting future host-policy changes. The runner has no Grid/VNC service, published port, host credential-store mount or persisted browser profile.

## Start with the synthetic checks

Use the development checkout with Python 3.10 or later and Podman available. Run these commands from its repository root in PowerShell or a Linux terminal:

```text
python scripts/run_selenium.py describe-secrets
python scripts/run_selenium.py describe-config
python scripts/run_selenium.py build
python scripts/run_selenium.py self-test
```

The first two commands display the public [credential contract](../integration-test/selenium_runner/secret-contract.json) and [configuration contract](../integration-test/selenium_runner/config-contract.json). They read no private inputs. `build` may download the base image and packages; it does not contact APEX. `self-test` runs the maintained Journal HTML, JavaScript and CSS in a real browser with synthetic API responses and no container network access. Omitting the command selects `self-test`.

The seven Journal browser cases cover empty/populated views, independent pagination and focus, saved-evidence reopening, queued dialog closure, a legacy capture gap, and denial with a late response. Two additional setup cases exercise native-form creation/capture against a local fake application: the successful result is consumed by the existing verifier, and an uncertain ask stops without retrying. These checks use synthetic API/model responses and do not establish that the native APEX application or real accounts work.

| Command | Effect | What success establishes |
| --- | --- | --- |
| `describe-secrets` | Prints the two-account credential contract; no Podman or target contact. | Required credential fields are discoverable. |
| `describe-config` | Prints the target/fixture configuration contract; no Podman or target contact. | Required configuration fields are discoverable. |
| `validate-config --target-config <TARGET_JSON> --fixtures-config <FIXTURES_JSON>` | Reads only the two local configuration files; no Podman, credentials or network. | Configuration satisfies the schema. Missing/invalid fields are reported without their values; runtime readiness is not established. |
| `build` | Checks rootless Podman, stages an allowlist of source files outside the checkout, builds a local image. | Image construction; dependency downloads may be needed. |
| `self-test` | Runs Selenium against synthetic local content with `--network none`; no secrets. | Browser behavior against the selected source snapshot. |
| `validate-secrets` | Checks the two account secrets have driver `file`, mounts them in a network-disabled container, validates their JSON. No target/fixture configuration is needed. | The engine can supply structurally valid credentials; it does not test whether they authenticate. |
| `setup-journal --target-config <TARGET_JSON> --fixtures-output <NEW_FIXTURES_JSON>` | Checks the target/accounts/candidate, creates the bounded synthetic scenario records, and captures a fresh fixture manifest and recovery sidecars. | The reported setup and capture outcomes; it does not establish that the Journal verification suite passed. |
| `live-journal --target-config <TARGET_JSON> --fixtures-config <FIXTURES_JSON>` | Validates configuration before Podman, then revalidates configuration and credentials in the container before contacting APEX. | Only the cases and outcomes reported for that run. |

Use `--connection <PODMAN_CONNECTION>` to select an existing connection without changing the default. Use `--work-dir <EXTERNAL_WORK_DIR>` for staging outside either application checkout; the default is the coordination project's `agent-work/selenium-podman-runner` directory. `--output <RESULT_JSON>` optionally writes the sanitised receipt; otherwise output is on standard output. Its parent directory must already exist. Do not use a source directory as a private input or temporary output location. The build receipt records source fingerprints and the image ID; run receipts also report installed Selenium, Chromium and driver versions. Rebuild after a runner or included application-source change.

On Windows, Podman runs Linux containers in a Podman machine. Check the selected connection is rootless and start its existing machine if necessary. The launcher does not switch to a rootful connection, reconfigure the machine, create a machine or weaken the browser sandbox to recover from a failure.

## Separate configuration from credentials

Setup needs **two Podman secrets**, one per account, the ordinary target JSON file, and a new output destination. It produces the captured scenario manifest that verification consumes through `--fixtures-config`. The operator does not enter context titles, record IDs, revisions, markers or counts. Each target/fixture input is a UTF-8 JSON object, at most 65,536 bytes. All fields below are required by the verifier; unknown and duplicate fields are rejected. Keep usernames/passwords out of configuration files.

| Input | Required information | Why the suite needs it |
| --- | --- | --- |
| Target configuration file | `app_url`, `expected_app_id` | Select the allocated test application and check its APEX identity. |
| `kce_apex_user_a` | `username`, `password` | Create and later verify the populated, empty and other-owned conversations. |
| `kce_apex_user_b` | `username`, `password` | Create a separately owned conversation for cross-account access checks. |
| Captured scenario manifest (`--fixtures-config`) | `populated`, `empty`, `other_owned`, `foreign` objects described below | Carry scenario-derived titles, captured record identifiers and independently established expected results into verification. |

Store populated configuration outside both application checkouts, using your normal local file access controls. Synthetic fixture metadata is configuration, not a password. A private target address or revealing content still deserves appropriate handling; do not replace synthetic fixtures with personal conversations. The launcher sends configuration through stdin to the disposable container, never as argument values, environment variables, image contents or a host-directory mount. Configuration values are excluded from receipts.

Earlier versions used `kce_apex_target` and `kce_apex_journal_fixtures` secrets. They are no longer read or inspected. The runner does not migrate, export or delete any existing secret; prepare the configuration files separately. Existing account secret names and JSON shapes are unchanged.

No database username/password, ADMIN account, wallet, OCI signing key, model credential, GPG private key or GPG passphrase is supplied to the runner. Both APEX accounts must already be permitted to use the application, including its onboarding/learning-ready requirements. The accounts must differ even when compared without letter case. This version supports the application's native username/password form; it does not automate external SSO or MFA.

### Target and accounts

`app_url` is the **session-free HTTPS friendly URL ending in `/my-contexts`** for the authorised isolated test application. Use port 443 or omit the port. Queries, fragments, embedded credentials and other ports are rejected. Do not paste a URL containing an APEX session. `expected_app_id` is the existing numeric [`<KCV_APP_ID>`](deployment-parameters.md) encoded as a JSON string. The runner checks it against the native login form's `pFlowId` before typing credentials and against `apex.env.APP_ID` after login.

After login, the runner retains the native authenticated My Contexts route in process memory and reuses it within that browser session. It checks the origin, application, account and session when navigating. The authenticated route is not written to configuration or receipts; you do not need to supply or store a session URL.

Save the following shape as your target JSON file. These examples contain placeholders; they are not runnable fixture values:

```json
{
  "app_url": "https://apex.example.invalid/ords/r/<WORKSPACE_ALIAS>/<APP_ALIAS>/my-contexts",
  "expected_app_id": "<KCV_APP_ID>"
}
```

Each account secret has the same shape:

```json
{
  "username": "<SYNTHETIC_TEST_ACCOUNT>",
  "password": "<APPLICATION_LOGIN_PASSWORD>"
}
```

Usernames may contain up to 255 characters; passwords up to 4,096. Nonempty Unicode values and password leading/trailing spaces are preserved. Control characters and values containing only whitespace are rejected. JSON quoting still applies: a literal quote or backslash in a password must be escaped in the JSON representation.

### Create and capture the scenario fixtures

After building the runner and [storing the account credentials](#store-or-replace-the-account-secrets-from-powershell), use an allocated test application with the reviewed Journal candidate already deployed. Both accounts must be able to create, review/apply and start personal contexts. Setup does not install the application, create users or grant access.

Choose a new filename in an existing local directory outside both application checkouts. For example, create a new run directory and select its `fixtures.json` path. That file and its `fixtures.json.setup.json` and `fixtures.json.capture.json` sidecars must all be absent. An optional `--output` receipt path must also be fresh and distinct from the inputs and capture files. Keep earlier manifests and historical drafts intact. Use the same `<NEW_FIXTURES_JSON>` path in both commands:

```text
python scripts/run_selenium.py --connection <PODMAN_CONNECTION> setup-journal --target-config "<TARGET_JSON>" --fixtures-output "<NEW_FIXTURES_JSON>"
python scripts/run_selenium.py --connection <PODMAN_CONNECTION> live-journal --target-config "<TARGET_JSON>" --fixtures-config "<NEW_FIXTURES_JSON>"
```

Run the second command after setup exits successfully and reports `setup.state: "captured"` (**fixtures captured**). There is no manual transfer of titles, IDs or counts between these stages. The fixed, versioned [scenario pack](../integration-test/selenium_runner/setup-scenarios.json) adapts the fictional booking-change/service and Double Diamond scenarios. It uses predefined regression questions rather than replaying the earlier answer-led walkthroughs or evaluating model-answer quality.

Setup creates **three contexts and four conversations**. A's service context contains the populated conversation and a separately started empty conversation; A's Double Diamond context contains the other-owned conversation; B's service context contains the foreign conversation. Titles retain the scenario meaning and include a unique test/run suffix. Setup creates new records; it does not adopt, edit, archive or delete an existing personal context.

The success recipe makes **13 ask actions**: 11 in the populated conversation, one in the other-owned conversation and one in B's conversation. It also saves **21 explicitly synthetic notes** in the populated conversation, using the `other` method rather than claiming human source review or learning. Each completed populated ask must yield a saved user/assistant pair, giving 22 retained turns. The empty conversation has no asks or notes, although starting it still creates application/provider state.

These are bounded test actions, not a claim of 13 total model calls. Context activation and answer generation can also perform configured database, graph, embedding and model work. Actual cost and latency depend on the deployed application and are not established by local synthetic checks. Setup allows up to 3,600 seconds overall and 180 seconds per ask; a timeout stops the run rather than retrying the operation.

Before creation, setup checks the target, fresh output paths, rootless engine, file-driver credentials, native application identity and the deployed `explorer.js` bytes. It checks B's login first, then A's, and checks B again before B's writes. The deployment check derives the same-origin script URL from the native login branding asset and compares its full SHA-256 with the built source. Missing/ambiguous branding, a redirect, an unexpected origin or a source mismatch fails the preflight. This check does not certify the entire deployed application.

Creation uses the existing native Create context → Save draft → Review and Apply → Start conversation flow, then the authenticated ask/note operations. Setup captures actual saved titles, application conversation IDs, answer IDs/revisions and short saved-content markers. It records successful mutations and reconciles their identifiers/counts with the owner's saved-history, note and trace reads. Expected totals do not come from the Journal display under test. A marker checks retained-record traceability, not answer correctness.

The host writes an immutable reservation at `<NEW_FIXTURES_JSON>.setup.json` before launching the setup container. When a valid terminal capture returns, it writes `<NEW_FIXTURES_JSON>.capture.json` with the final known operation state and, on successful capture, the complete fixture payload. Only then does it publish the validated fixture manifest atomically without replacing an existing file. A competing file created after preflight also prevents publication. The private container-to-host capture travels through a bounded internal pipe and is stripped from terminal/result receipts. On Windows, capture files inherit the directory's access controls; select the directory accordingly. See [setup recovery](#recover-a-setup-run) before repeating an interrupted run.

### Captured manifest reference

This is the generated file's schema, also supported for separately prepared fixtures. It is not a manual setup checklist. Each fixture conversation must appear within the **first 20 conversations** shown by its context overview. Keep scenario/run provenance in the separate sidecars rather than adding unsupported fields to this JSON.

| Fixture object | Required fields and expected state |
| --- | --- |
| `populated` — owned by A | `context_title`: exact unique title searchable in My Contexts. `conversation_id`: its saved conversation ID. `turn_count` and `note_count`: exact retained totals, JSON integers from **21 to 200** each. `answer_id`: positive integer ID of an assistant answer on the latest 20-turn page with recorded evidence. `answer_revision`: its recorded revision value, without the surrounding “recorded revision” label. `answer_marker`: distinctive synthetic text in that latest-page answer. `note_marker`: distinctive synthetic text on the latest notes page. |
| `empty` — owned by A | `context_title`, `conversation_id`; zero retained turns and zero retained notes. |
| `other_owned` — owned by A | `context_title`, `conversation_id`, `answer_id`; a different conversation and an assistant answer within its **latest 200 retained turns**, for same-owner/different-conversation checks. The runner positively checks the answer under A. |
| `foreign` — owned by B | `context_title`, `conversation_id`, `answer_id`; a conversation owned only by B and an assistant answer within its **latest 200 retained turns**, for cross-account checks. The runner positively checks the answer under B. |

All four conversation IDs must differ. The three answer IDs must also differ and be positive JSON integers no greater than `9007199254740991`. Conversation IDs accept only letters, digits, `_` and `-`, up to 128 characters. Context titles accept up to 255 characters; revision/marker fields up to 1,000. No string may be empty, whitespace-only or contain control characters.

Fixture JSON file structure with synthetic placeholders and illustrative numbers:

```json
{
  "populated": {
    "context_title": "<A_POPULATED_CONTEXT_TITLE>",
    "conversation_id": "A_POPULATED_CONVERSATION_ID",
    "turn_count": 22,
    "note_count": 21,
    "answer_id": 100001,
    "answer_revision": "<RECORDED_REVISION>",
    "answer_marker": "<SYNTHETIC_SAVED_ANSWER_TEXT>",
    "note_marker": "<SYNTHETIC_SAVED_NOTE_TEXT>"
  },
  "empty": {
    "context_title": "<A_EMPTY_CONTEXT_TITLE>",
    "conversation_id": "A_EMPTY_CONVERSATION_ID"
  },
  "other_owned": {
    "context_title": "<A_OTHER_CONTEXT_TITLE>",
    "conversation_id": "A_OTHER_CONVERSATION_ID",
    "answer_id": 100002
  },
  "foreign": {
    "context_title": "<B_CONTEXT_TITLE>",
    "conversation_id": "B_CONVERSATION_ID",
    "answer_id": 100003
  }
}
```

For separately prepared fixtures, obtain titles, markers, IDs and exact retained counts from setup receipts or an independent baseline. Do not derive expected counts solely from the Journal response being tested and compare that response with itself. The 21–200 turn/note bounds above are this suite's pagination coverage requirements, not ordinary application configuration. A historical scenario with fewer records cannot cover those boundary checks without additional setup. The Journal intentionally does not display an invented total. Its **Open saved answer evidence** control identifies the assistant answer. The verifier follows app-generated conversation links; it does not assemble checksum-bearing Home URLs from supplied conversation IDs. A session-checksum rejection alone would not prove ownership enforcement.

Historical walkthroughs may supply draft titles, IDs, revisions and markers. Record their provenance separately and use JSON `null` for unknown fields; do not estimate retained totals from the number of recorded questions. `validate-config` reports missing fields but does not establish that recovered records still exist, belong to the configured accounts, or are visible on the required pages. A historical demonstration URL is not automatically an allocated test target.

Deploy the reviewed Journal candidate separately before setup or verification. Setup uses the full asset-hash preflight described above. The existing `live-journal` command compares the `explorer.js` script URL's `v=` marker with the maintained source hash prefix; its check is a version marker, not a fetch/hash of served bytes. Neither check certifies the whole deployed application. A hosted application is not ready merely because a local container build succeeded. See [Journal acceptance scenarios](my-contexts-manual-test.md#review-a-saved-conversation-in-journal) for the wider runtime and human checks.

## Validate an existing captured manifest

Run this from the host terminal and development checkout. It works without Podman, GPG or passwords:

```text
python scripts/run_selenium.py validate-config --target-config "<TARGET_JSON>" --fixtures-config "<FIXTURES_JSON>"
```

This check is optional after successful setup, which already validates its captured manifest. It is useful for an existing historical or separately prepared file. Replace both path tokens with those external files. A draft with null or absent values fails with known field paths marked `CONFIG_MISSING`. Correct target settings directly; resolve fixture gaps from setup/capture evidence or run a new authorised setup into a fresh destination. Do not invent a value merely to satisfy validation. A schema pass does not confirm deployment, current ownership, retained counts, page position or target reachability.

## Store or replace the account secrets from PowerShell

Use **PowerShell 7** in a private interactive terminal. This runner requires Podman's **`file` driver**. No GPG key, passphrase, `pass` store or Linux-shell setup is needed. The driver stores credentials in permission-protected files inside the rootless engine; **Podman does not encrypt them at rest**. Disk/backup protection is a separate host responsibility and is not verified by the runner. [Podman secret drivers](https://docs.podman.io/en/latest/markdown/podman-secret-create.1.html)

The function below checks the rootless connection before prompting, accepts only the two account handles, and validates input before replacement. `Get-Credential` prompts locally for the username and masked password. The JSON travels through UTF-8 stdin, never through a password argument, environment variable or temporary file. Do not enable terminal transcription/debug tracing or paste credentials into chat/source. Clearing variables does not guarantee erasure of plaintext process memory.

```powershell
function Set-KceAccountSecret {
    param(
        [Parameter(Mandatory)]
        [ValidateSet('kce_apex_user_a', 'kce_apex_user_b')]
        [string]$Name,
        [string]$Connection = 'podman-machine-default'
    )

    $Name = $Name.ToLowerInvariant()
    $kceRootless = podman --connection $Connection info `
        --format '{{.Host.Security.Rootless}}' 2>$null
    if ($LASTEXITCODE -ne 0 -or $kceRootless -ne 'true') {
        throw 'The selected rootless Podman connection is unavailable.'
    }

    $kceCredential = Get-Credential -Message "APEX credentials for $Name"
    if ($null -eq $kceCredential) { return }
    $kcePreviousEncoding = $OutputEncoding
    try {
        $OutputEncoding = [System.Text.UTF8Encoding]::new($false, $true)
        $kceAccount = @{
            username = $kceCredential.UserName
            password = $kceCredential.GetNetworkCredential().Password
        }
        foreach ($kceField in @('username', 'password')) {
            $kceLimit = if ($kceField -eq 'username') { 255 } else { 4096 }
            if ([string]::IsNullOrWhiteSpace($kceAccount[$kceField]) -or
                $kceAccount[$kceField].Length -gt $kceLimit -or
                $kceAccount[$kceField] -match '[\x00-\x1F\x7F]') {
                throw 'Credentials must be nonempty, within length limits and contain no control characters.'
            }
            try { $null = $OutputEncoding.GetByteCount($kceAccount[$kceField]) }
            catch { throw 'Credentials contain invalid Unicode; nothing was replaced.' }
        }
        $kceJson = $kceAccount | ConvertTo-Json -Compress
        if ($OutputEncoding.GetByteCount($kceJson) -gt 65534) {
            throw 'Credential JSON is too large; nothing was replaced.'
        }
        try {
            $kceJson | podman --connection $Connection secret create `
                --replace --driver file $Name - >$null 2>$null
            if ($LASTEXITCODE -ne 0) { throw 'Storage failed.' }
        }
        catch {
            throw "Podman could not store $Name. Check the connection and store access."
        }
        Write-Host "Stored $Name"
    }
    finally {
        $OutputEncoding = $kcePreviousEncoding
        $kceJson = $null
        $kceAccount = $null
        $kceCredential.Password.Dispose()
        $kceCredential = $null
    }
}

Set-KceAccountSecret kce_apex_user_a
Set-KceAccountSecret kce_apex_user_b
```

Use the existing test account selected for A's scenario records for the first prompt and the distinct B account for the second. For an existing manifest, they must be its actual owners. The public guide intentionally contains no populated account identities or target address. Password spaces, Unicode, quotes and backslashes are preserved by the JSON conversion.

A cancelled prompt or local validation failure does not invoke replacement. Once Podman starts `--replace`, replacement is **not atomic** in the tested Podman 5.8.2: storage failure can remove an earlier secret. Do not assume the old value survived a storage error. Replacement affects new containers; it does not change an existing container's mounted secret. Never use `podman secret inspect --showsecret` to diagnose real credentials. [Replacement implementation](https://raw.githubusercontent.com/containers/podman/v5.8.2/vendor/go.podman.io/common/pkg/secrets/secrets.go)

Earlier runner versions required `pass`. Re-enter each account privately through the function if its existing handle uses that driver. The runner does not export, migrate or delete credentials automatically, and it does not remove any GPG keys/stores you may have created. Only the two named handles supplied to the function are eligible for replacement. Target and fixture configuration remain separate.

## Validate, then explicitly run against APEX

From the host terminal and development checkout, select the same rootless engine connection used for secret setup:

```text
python scripts/run_selenium.py --connection <PODMAN_CONNECTION> validate-secrets
```

This command reads only the two account secrets inside a network-disabled container. It needs no configuration files. A pass proves delivery and credential schema only; it does not establish that credentials authenticate.

After [setup and capture](#create-and-capture-the-scenario-fixtures) succeeds, or an existing manifest has been independently prepared and validated, explicitly select the live suite:

```text
python scripts/run_selenium.py --connection <PODMAN_CONNECTION> live-journal --target-config "<TARGET_JSON>" --fixtures-config "<FIXTURES_JSON>"
```

The live cases log in as A, open and page its populated fixture, reopen the same saved evidence, check empty and other-owned conversations, then use a new browser session to log in as B and open B's fixture. Same-owner/different-conversation and cross-account denial checks invoke the authenticated APEX read callbacks with the specified synthetic IDs; they are distinct from the synthetic UI denial/race tests. They do not infer ownership protection from a forged URL or a login-page rejection.

Pagination checks bounded pages and the exact fixture totals; repeated assistant-answer IDs fail. Notes expose no stable IDs in this UI, so visible note-count consistency does not prove every note's individual identity. Identical note prose is allowed and is not treated as proof that a page repeated.

Opening a conversation can establish the application's authenticated attachment and write to the database. Finding a context uses [My Contexts Search](../sql/extensions/12_my_contexts_api.sql), which may compute a [database-local query embedding](../sql/extensions/21_context_search.sql) when `KCV_CONTEXT_MINILM` is configured. The `live-journal` verification command makes no OCI/cloud inference request and generates no new answer or note, but it is not a zero-inference or zero-write database operation. Setup has the additional creation/model effects described above. Neither command installs/upgrades an application or changes access grants. No model credential is passed to the runner.

Terminal/result receipts deliberately exclude private URLs, usernames, passwords, fixture content/IDs and raw WebDriver exception text. They contain allowlisted outcomes, static codes and bounded metadata; successful setup also identifies its safe generated run token, captured-manifest digest and planned action counts. Generated fixtures and their private recovery sidecars are separate local files. This runner produces no screenshots, videos, page-source dumps, browser logs, network traces or persisted cookies. The file driver supplies the selected plaintext credentials to the container; both Podman storage and the running browser process must be protected by the host.

### Recover a setup run

A failed or incomplete capture cannot publish a ready fixture manifest. Keep both recovery files when present:

| File | Meaning |
| --- | --- |
| `<NEW_FIXTURES_JSON>.setup.json` | Immutable prelaunch reservation with run token, scenario-pack hash and planned titles. Its initial `unknown` state is retained even after success; it is not the final outcome. |
| `<NEW_FIXTURES_JSON>.capture.json` | Validated terminal capture, including known record IDs and the confirmed/unknown operation ledger. Its `fixtures` value is complete only when capture succeeded; otherwise it is `null`. It is written before final manifest publication. |

These files contain no account credentials or full answer transcript. A lost container/browser/channel may leave only the reservation: the outcome is **unknown**, even if the last visible step appeared incomplete. An ordinary setup receipt can report `not_started`, `partial`, `unknown` or `captured`; interpret it with the retained files rather than treating every nonzero exit as no application work.

Reconcile the recorded run in the selected application before starting another setup. Do not assume that a timeout means no record was saved, and do not remove sidecars simply to bypass the fresh-output check. There is no automatic retry, resume, rollback or application-record cleanup. A deliberate later setup needs a new destination and creates additional records and model/database work.

If application work completed but manifest publication failed, records can exist without a final `fixtures.json`; the complete private capture, when available, supports reconciliation. If only later receipt writing fails, a valid manifest can already exist and the failure response reports `setup.state: "captured"`. Check the file with `validate-config` and resolve the receipt failure; do not rerun setup to recreate the records. A captured manifest means **fixtures captured**; only a separate `live-journal` run supplies Journal verification results.

## Recover and interpret results

Use the reported static code and command stage:

| Code | Next action |
| --- | --- |
| `CONFIG_MISSING`, `CONFIG_INVALID`, `CONFIG_UNKNOWN_FIELD` | Edit the reported known field or object in the target/fixture file, then repeat `validate-config`. Unknown input key names and values are not echoed. |
| `CONFIG_UNREADABLE`, `CONFIG_JSON_INVALID`, `CONFIG_DUPLICATE_FIELD`, `CONFIG_SIZE_INVALID` | Check the selected file locally: readable UTF-8 JSON object, no duplicate keys, at most 65,536 bytes per file. |
| `CONFIG_SCHEMA_INVALID` | Read the accompanying offline field issues. No browser is started for invalid configuration. |
| `CONFIG_NOT_APPLICABLE` | Use target/fixture inputs with `validate-config` or `live-journal`; use target and `--fixtures-output` with `setup-journal`. Other modes do not consume these files. |
| `SETUP_TARGET_INVALID`, `SETUP_INPUT_INVALID`, `FIXTURES_OUTPUT_REQUIRED` | Supply the existing target JSON and a fresh `--fixtures-output` path. Setup does not take `--fixtures-config`. |
| `SETUP_OUTPUT_PARENT_REQUIRED`, `SETUP_OUTPUT_LINK` | Choose an existing external output directory without symlink/junction components. |
| `SETUP_OUTPUT_PARENT_CHANGED` | The output directory identity or resolved path changed between checks. Publication stopped; reconcile the destination and any retained setup records before another invocation. Do not blindly rerun setup. |
| `SETUP_OUTPUT_EXISTS`, `OUTPUT_OVERWRITES_CONFIG` | Preserve the existing file and any previous run. Choose a fresh, distinct destination only after reconciling any partial/unknown setup. Do not delete recovery files to retry. |
| `SETUP_OUTPUT_WRITE_FAILED` | Check local output-directory access and hard-link support. If setup already ran, reconcile its sidecars before another invocation. |
| `SETUP_ASSET_UNAVAILABLE`, `SETUP_ASSET_MISMATCH` | Check the native login branding asset and deployed Journal source in the selected application. There is no guessed-path or mismatched-source fallback. |
| `SETUP_IDENTITY_MISMATCH`, `SETUP_UI_UNAVAILABLE`, `SETUP_TITLE_COLLISION`, `SETUP_ACTIVATION_INCOMPLETE` | Inspect the reported setup state and recovery files; reconcile the account/application, native flow or created draft before another setup. |
| `SETUP_MUTATION_UNKNOWN`, `SETUP_DEADLINE`, `SETUP_RESPONSE_INVALID` | Stop and reconcile the run token and known operations. Do not replay a timed-out mutation. |
| `SETUP_CAPTURE_INVALID`, `SETUP_RECORD_MISMATCH`, `SETUP_BASELINE_NOT_EMPTY`, `SETUP_TRACE_UNAVAILABLE` | Capture did not establish the required saved records/evidence. Preserve the recovery files; do not fill missing IDs or totals by hand to force success. |
| `SETUP_RECIPE_INVALID` | Reconcile the maintained scenario pack and rebuild the runner; do not loosen the recipe/manifest checks for a run. |
| `PODMAN_UNAVAILABLE`, `ROOTLESS_REQUIRED` | Check/start the intended existing machine or select its existing rootless connection. |
| `IMAGE_UNAVAILABLE`, `IMAGE_STALE_REBUILD_REQUIRED` | Run `build` against the current source snapshot, then retry the check. |
| `SECRET_METADATA_UNAVAILABLE`, `FILE_DRIVER_REQUIRED` | Confirm both account handles exist in this rootless engine user's store and use `file`. Re-enter credentials privately if an old handle uses a different driver. |
| `SECRET_UNREADABLE` | Check secret existence, rootless-engine store access and mounted-secret delivery privately. |
| `SECRET_JSON_INVALID`, `SECRET_SIZE_INVALID`, `SECRET_SCHEMA_INVALID` | Correct the JSON/size/required fields privately, replace the affected secret, then repeat `validate-secrets`. |
| `TARGET_URL_INVALID`, `TARGET_APP_ID_INVALID`, `ACCOUNTS_NOT_DISTINCT`, `FIXTURES_NOT_DISTINCT` | Correct the corresponding contract input; validation deliberately does not echo its rejected value. |
| `JOURNAL_CANDIDATE_NOT_DEPLOYED` | Reconcile the allocated application and deployed asset with the reviewed source. Building this runner does not deploy APEX. |
| `LOGIN_FAILED`, `LOGIN_FORM_UNAVAILABLE`, `UNEXPECTED_LOGIN_ORIGIN` | Check the native login route/account privately. Do not repeatedly retry credentials or use the runner to bypass SSO/MFA. |
| `OUTPUT_INSIDE_CHECKOUT` | Choose a result path outside both application checkouts. |
| `RESULT_WRITE_FAILED` | Check the receipt destination. For setup, inspect `setup.state`: a reported `captured` manifest may already exist. Do not recreate its application records merely to rewrite the receipt. |

Other case-specific codes identify a failed assertion without disclosing the observed private data. Keep that distinction when reporting results: a failure to validate inputs is not a successful product test.

If Chromium cannot start with its sandbox, diagnose the host's rootless/user-namespace capability. There is no privileged, rootful, `--no-sandbox` or unconfined-seccomp fallback. After a login failure, resolve the test account privately before another live run; repeated credential retries are not a recovery strategy.

A fixture mismatch can mean the fixture changed or the wrong candidate is deployed. Reconcile the retained data and exact source/build identity before interpreting it as a product failure. A synthetic pass does not establish authenticated APEX behavior, native database authorization/compilation, installation, query performance, model-answer quality or human usability.

This runner adds browser checks to the existing [local and native validation](scenario-validation.md); it does not replace those suites or certify the learner release. Build and run receipts identify their own tested inputs.

Use each build/run receipt for its exact image, source inputs, browser versions and observed outcomes. Local synthetic success does not establish real secret delivery, native APEX setup, model latency/cost or authenticated ownership behavior. Those require a separately selected runtime run against the allocated application.
