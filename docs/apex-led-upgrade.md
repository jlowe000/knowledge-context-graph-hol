# APEX-led upgrade from v2.2.0 to v2.3.0

**v2.3.0 populated APEX-led upgrade.** The [package requirements](../db/verification/release-v2.3-paths-validation.json) require same-app replacement, native upgrade, readiness and saved-work checks. Check the matching external acceptance record for actual outcomes and limits; see the [evidence guide](scenario-validation.md). Start only from the verified published v2.2.0 schema and existing app. Older versions use the [published bridges](installation-paths.md#choose-the-experience-and-starting-state). Unknown or partial schemas need review.

## 1. Prepare the existing installation

Arrange a maintenance window and restorable recovery plan. Preserve owner, workspace, app ID/alias, learner accounts, credential/profile, public collection and private context/history graphs. Keep the old app export and package privately; an app export is not a full database backup.

Stop learner traffic and let work finish before replacing code. Verify the published v2.2.0 checkpoint `2.2.0-release-ready`, its 124 completed receipts and its full physical/program contract. Add only missing required grants/prerequisites; do not create a replacement owner/workspace or reset accounts.

Confirm the installer can reach App Builder with the [APEXlang import prerequisites](apex-led-administrator-preparation.md). Privately record a preservation baseline and a saved answer whose Sources and Answer lineage can be reopened afterward.

## 2. Replace the same application

1. Import the matching `apex/kcv-explorer.apx.zip` in the existing workspace.
2. Verify the existing app ID and alias against your recorded baseline. Choose **Change Application ID**, enter that existing ID and verify **Parsing Schema**. Choose **Import Application**, then review the existing target on the **Replace Application** confirmation and choose **Replace Application** once; do not auto-assign a new app.
3. After definition import, open **Supporting Objects** and choose **Upgrade Supporting Objects**. Confirm **Yes**, check the application and parsing schema, then choose **Next**.
4. Review **Pre-Install Validations**. If they pass, choose **Next**. On the upgrade confirmation page, choose **Install** once.
5. Wait for the complete result and inspect its upgrade checks. Definition replacement alone is not database upgrade completion.

A timeout does not establish that database work stopped. Use [recovery](deployment-recovery.md) before resubmission. Expected outcome: the same identities now use the v2.3.0 contract, with all 132 migrations complete through `2.3.0-reflection-ready` and full verification passed. No dataset reload, credential recreation or personal-revision republishing is part of this upgrade.

## 3. Review readiness and enable learners

The Supporting Objects upgrade deliberately leaves learning paused, even when the saved configuration and required checks are ready. Sign into the running app as the authorised workspace administrator; import may expire its earlier session. Follow [setup](deployment-setup.md), completing only missing checks. Keep ready credentials, profile, network, registrations and collection.

If Model connection test is PENDING, confirm the profile and use **Test model connection once**. If already READY, upgrading alone is no reason for another call. Do not click Save configuration or Load collection merely to repeat setup.

If learning is paused, six READY checks allow you to choose **Enable learning** explicitly. If the app already reports **Ready for learners**, retain that state without another setup operation. Record any maintenance-state change separately from preserved data. No manual 03 binding is needed after a successful guarded Supporting Objects upgrade.

## 4. Verify preserved work

Sign in as the original learner and reopen the original context and conversation. Open **Journal**, then the original saved answer's evidence as described in the [Journal check](../labs/my-contexts/my-contexts.md#task-6-review-one-conversation-in-journal). Confirm its pinned revision/collection without asking a new question. If Journal is missing, resolve the package/export mismatch rather than recreating work. Compare saved work and graph/evidence with the baseline. A new sign-in may add a session attachment; report the observed allowance rather than claiming every row is unchanged.

Follow the [optional reflection task](../labs/my-contexts/my-contexts.md#task-7-record-an-optional-reflection-on-one-answer) beside that same saved answer: save your interpretation, edit it as a new version, reopen it and inspect the earlier wording. Record this new synthetic test data separately from the preservation baseline.

Check normal navigation and setup restrictions. An explicit optional-model keyword-fallback banner is valid; it does not require replacing chat credentials. Keep learners out if required checks fail. Record the exact package, preservation and limits separately against the [installation requirements](../db/verification/release-v2.3-paths-validation.json).
