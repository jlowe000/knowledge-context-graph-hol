# APEX-led clean installation

**v2.3.0 APEX-led clean installation.** Follow the [package requirements and evidence guide](scenario-validation.md), and check the matching external acceptance record for observed results and limits. This procedure does not itself establish a successful wizard completion. Use an empty project schema and new app. An existing published v2.2.0 app uses [APEX-led upgrade](apex-led-upgrade.md); older versions first use the [supported bridges](installation-paths.md#choose-the-experience-and-starting-state).

## Before opening App Builder

The facilitator completes [administrator preparation](apex-led-administrator-preparation.md): ADB capabilities, Java, owner grants/quota, mapped workspace, installer/learner accounts, OCI model access and import prerequisites. The ZIP cannot provision OCI or grant itself database privileges.

Have the reviewed `apex/kcv-explorer.apx.zip` and package manifest. Keep it intact; a GitHub source archive or SQL bundle is not this installer. No Python, SQLcl, wallet or local Java is required by the workspace installer.

## 1. Import the new application

1. Enter the intended workspace's **App Builder**. Confirm the parsing schema is the new empty project owner.
2. Choose **Import**, select `apex/kcv-explorer.apx.zip` and choose **Application, Page or Component Export**. Do not unzip/edit it.
3. Choose **Auto Assign New Application ID**, unless an administrator reserved an unused ID for this workspace. Record the assigned ID/alias privately.
4. Complete the app-definition import. Open the imported application's **Supporting Objects** and choose **Install Supporting Objects**.
5. Confirm the parsing schema, choose **Next** and review the validation results. On the confirmation page, choose **Import** once to install the Supporting Objects.
6. Wait for the installation result and inspect its prerequisite/schema checks. Supporting Objects creates the ordered backend, compiles/verifies it and binds it to this app/workspace.

Expected outcome: app and backend installation succeed for the intended owner. No credential, personal graph or learner answer is restored from the ZIP. App-definition import alone is insufficient.

Do not also run the SQL-first fresh installer. If installation reports a failure, times out or stays on its execution page, the database may still be working. Do not refresh or resubmit that execution page. Have the facilitator inspect actual activity and installation state using [recovery](deployment-recovery.md) before another submission; do not delete objects or receipts to make a partial target appear clean.

## 2. Complete setup

Run the app and sign in with its authorised **workspace-administrator account**. This native APEX account may differ from the database login used to reach Builder. A learner account cannot invoke Deployment setup.

Follow [guided setup](deployment-setup.md#apex-guided-setup): network, owner-local credential, profile/test, conversation components and pinned public collection. Credential creation is optional when the facilitator already prepared it.

Expected outcome: six READY checks, then explicit **Enable learning**, then **Ready for learners**. Refresh readiness does not call a model or automatically retry failed work.

## 3. Verify the learner handoff

Sign out of the installer account. With an individual app-only account:

1. Open Sample Contexts and copy one into My Contexts. Check fictional identity fields are cleared; enter a non-sensitive learning purpose.
2. Save, review and apply it. Ask one bounded question and inspect Sources and Answer lineage for evidence/limits.
3. Open **Journal** in that owned conversation and follow the [saved-conversation check](../labs/my-contexts/my-contexts.md#task-6-review-one-conversation-in-journal). Sign out/in and reopen its saved answer and evidence without asking again. If Journal is missing, have the installer resolve the package/export mismatch.
4. Follow the [optional reflection task](../labs/my-contexts/my-contexts.md#task-7-record-an-optional-reflection-on-one-answer) on that saved answer. Save, reopen, edit and inspect earlier versions. Confirm the original answer and evidence remain unchanged. Skipping reflections is valid for normal app use.
5. Verify a separate learner cannot see this library or enter setup; record any checks not performed.

These are package acceptance steps, not automatic results of import. Use the [installation requirements](../db/verification/release-v2.3-paths-validation.json) to identify required cases, and record actual outcomes separately against the exact package and artifact hashes. Share the app URL privately; learners need no OCI, database or Builder login. Continue with [My Contexts](../labs/my-contexts/my-contexts.md).
