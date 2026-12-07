# APEX application deployment

This v2.3.0 package contains two application transports. The [installation requirements](../db/verification/release-v2.3-paths-validation.json) specify clean installation and direct upgrade from published v2.2.0. Obtain the matching external acceptance record and its limits before selecting a deployment. Historical route results do not establish acceptance of different package bytes.

| Route | Artifact | Backend/readiness |
| --- | --- | --- |
| APEX-led clean or supported upgrade | [kcv-explorer.apx.zip](kcv-explorer.apx.zip) in App Builder | Supporting Objects Install/Upgrade verifies and binds the schema; guided setup explicitly enables learning |
| SQL-first new app | [20_install_apex.sql](../sql/install/20_install_apex.sql) | Ordered schema first, app import, generated 03 binding, final model-test/readiness/enable gates |
| SQL-first existing app | [20_upgrade_apex.sql](../sql/install/20_upgrade_apex.sql) | Upgrade schema and same app ID, then binding/readiness; saved data retained |

Use the [installation selector](../docs/installation-paths.md). For a distribution from the release branch, extract the repository archive and select `apex/kcv-explorer.apx.zip`. A separately supplied versioned `kcv-explorer-2.3.0.apx.zip` is usable when its hash matches; a complete distribution ZIP includes the SQL-first files and learner guides. These filenames do not imply a published v2.3 tag or GitHub Release. A GitHub source archive is not the application ZIP. The standard [SQL app export](kcv-explorer.sql) is definition-only; importing it alone is not a complete installation. Do not run both Supporting Objects and a second SQL-first schema installer.

For Worksheet app installers, select the complete outer DECLARE through END without the final slash and use **Run Statement** for target binds. Schema parts use **Run Script**. Use the actual owner, not ADMIN with CURRENT_SCHEMA changed.

APEXlang is maintained by dev; package users need no authoring environment. APEX 26.1-compatible support and the APEXlang route's ORDS/REST prerequisites are described in [administrator preparation](../docs/apex-led-administrator-preparation.md). Do not alter version metadata to force import.

The export includes application definitions, versioned assets and applicable attribution. It does not contain learner rows, credentials, app accounts, downloaded PDFs or populated personal graphs. The [architecture](../docs/architecture.md) explains runtime services; [deployment readiness](../docs/deployment-setup.md) explains the six required checks and optional keyword fallback.

After installation or upgrade, confirm an owned conversation exposes [Journal](../labs/my-contexts/my-contexts.md#task-6-review-one-conversation-in-journal) and can reopen saved evidence. Also check **Reflection and history** beside a saved answer, including save/edit/reopen and retained earlier versions. If either control is missing, have the installer verify the package and application export; do not recreate saved work to compensate.
