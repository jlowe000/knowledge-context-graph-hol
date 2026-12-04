# Model authentication for the release

**Normal setup for all three experiences:** after static-schema installation, workspace/account creation, app import and owner binding, use the installed app's [Deployment setup](deployment-setup.md#apex-guided-setup). Enter signing-key inputs only in its dedicated credential form, select the credential under Configure model access, save the approved configuration and explicitly test the model. The app registers the profile; do not also run the manual creation/registration/greeting scripts.

The OCI identity, key registration and IAM prerequisites below still apply. Manual SQL sections are separately labelled headless/diagnostic alternatives, not the normal SQL-first or DEV-led credential-entry route. Optional local embedding-model setup is separate.

Use the actual project owner selected during setup; KCV_LAB below is the default example. ADMIN scripts take `KCV_SCHEMA` for custom targets. Keep chat model authentication separate from public GitHub loading and local ONNX search. Follow the [configuration lab](../labs/configure-database/configure-database.md) for ordering: the verified schema/settings table must exist before profile registration.


Choose one path. Both use the same `KCV_GENAI` profile and the same lab code. A database grant permits package use; OCI IAM separately authorizes inference. The user-key path is the default in the example profile.

Create the credential privately in the actual owner. A tested fresh setup rejected a schema-qualified credential name during profile creation; this guide uses an owner-local credential rather than promising cross-schema reuse.

| Choice | OCI identity making model calls | Database credential | Dynamic group |
| --- | --- | --- | --- |
| User API signing key | Your OCI user | `OCI_USER_CRED`, owned by KCV_LAB | Not required |
| Resource principal | This Autonomous Database | `OCI$RESOURCE_PRINCIPAL` | Required for this documented path |

## Credential entry through the installer app

After APEX-led Supporting Objects succeeds, or after SQL-first/DEV-led schema verification, app import and owner binding, use [Create a local OCI signing credential](deployment-setup.md#create-a-credential-privately-if-needed) as the authorised workspace administrator. This uses the same OCI signing-key identity described below, creates only owner-local OCI_USER_CRED and refuses replacement. It does not create an OCI identity or grant IAM permission. A facilitator-prepared credential remains an alternative; do not perform both creation routes for an existing name.

The dedicated masked fields are the only runtime app fields intended for private-key entry. Profile configuration accepts only names/configuration. Review platform logging controls; bounded earlier canary tests do not prove universal audit/request-log protection.

## A. Existing OCI user credentials

For the optional manual Worksheet alternative below, match each value to its **field name**, not its position. `OCI_FINGERPRINT` is the short fingerprint shown for the registered public key, not the private-key body or a file path. `OCI_PRIVATE_KEY` takes the matching unencrypted key body without PEM BEGIN/END lines. Use Run Statement on the complete BEGIN–END block without the slash. If a bind is reported undeclared, reopen that complete block through Run Statement. A fingerprint-length error is an input-field check; inspect the field privately rather than sharing the entered values.

`OCI_USER_OCID` must identify the OCI user under whose API Keys settings the matching public key is registered. Check that user identifier explicitly: the tenancy, fingerprint and model configuration can all be correct while a different user OCID still causes `ORA-20401`. Successful credential creation does not establish inference access; the explicit model test does. After correcting only the credential under the same name, retain the existing profile, dataset and app, and retry the model test once.

Use this path if your OCI user already has inference permission in the intended compartment. Console/SSO access alone does not supply a database credential: this path requires an **OCI API signing key**, rather than your Console password, an OCI auth token or a Generative AI bearer API key. Oracle documents the [signing-key credential parameters](https://docs.oracle.com/en/cloud/paas/autonomous-database/serverless/adbsb/dbms-cloud-subprograms.html).

1. In your OCI user's API Keys settings, identify an existing registered signing key or register a public key according to your organisation's process. You need the user OCID, tenancy OCID, matching fingerprint and corresponding private key. If you already use an OCI CLI configuration, its `user`, `tenancy` and `fingerprint` fields supply the first values; `key_file` points to the private key, not a value the database can read.
2. Confirm your user group has inference access in the compartment you will put in the profile. Reuse existing permissions where sufficient. An administrator can grant chat inference with a compartment-scoped policy such as the following, replacing the placeholders and using your identity-domain-qualified group name where applicable:

```text
Allow group <domain>/<group-name> to use generative-ai-chat in compartment <inference-compartment>
```

This lab calls chat models. Model discovery in the Console may separately require `inspect generative-ai-model`; dedicated endpoints or other operations may need additional permissions. See [Generative AI model permissions](https://docs.oracle.com/en-us/iaas/Content/generative-ai/models-api-permissions.htm). Permission for a different region/compartment/model does not establish that this profile's selection will work.

3. As ADMIN, run the current [grants script](../sql/admin/02_grants.sql), with KCV_SCHEMA set to the actual owner; it includes direct `DBMS_CLOUD` execution access. If you ran an earlier version, rerun this additive grants script.
4. Continue in the installed app's [credential form](deployment-setup.md#create-a-credential-privately-if-needed) after import and binding. Skip manual creation below when using that flow. If OCI_USER_CRED already exists, retain it and review its intended identity instead of recreating it.

### Optional manual credential creation

Use this only when deliberately choosing a headless/facilitator alternative. As the actual project owner (KCV_LAB is the default example), create the credential below. Select `BEGIN` through `END;`, excluding `/`, and use **Run Statement** so Worksheet prompts for bind values. Supply the private key body without the PEM BEGIN/END lines; passphrase-protected keys are unsupported. Keep the key out of saved scripts, Git, screenshots and chat. Use an approved private credential-entry interface if your environment does not permit secret values in Worksheet bind dialogs.

<!-- include-sql: sql/schema/00_user_credential_worksheet.sql -->

```sql
BEGIN
  DBMS_CLOUD.CREATE_CREDENTIAL(
    credential_name=>'OCI_USER_CRED',
    user_ocid=>:OCI_USER_OCID, tenancy_ocid=>:OCI_TENANCY_OCID,
    private_key=>:OCI_PRIVATE_KEY,
    fingerprint=>:OCI_FINGERPRINT);
END;
/
```

[Script: 00_user_credential_worksheet.sql](../sql/schema/00_user_credential_worksheet.sql)

<!-- /include-sql -->

The credential is stored in the database, so treat this as granting the lab schema use of that OCI identity. See Oracle's [credential storage documentation](https://docs.oracle.com/en-us/iaas/autonomous-database-serverless/doc/autonomous-manage-credentials.html). An existing `OCI_USER_CRED` is not overwritten; inspect its ownership and intended use first. A credential in ADMIN's schema is not the lab user's credential.

For a user signing key, skip resource-principal setup. Return to [Deployment setup](deployment-setup.md#apex-guided-setup) for profile configuration/testing, or continue with the explicitly optional manual profile alternative below. Do not perform both.

## B. Resource principal alternative

This path uses the database identity. An OCI IAM administrator performs the first two steps in the Console; they cannot be performed in SQL Worksheet.

1. Create a dynamic group, for example `KCV_ADB_GENAI`, whose matching rule selects only this database:

```text
resource.id = '<autonomous-database-OCID>'
```

Use the database resource OCID from its OCI details, not its database name or compartment OCID. Oracle explains identity-domain placement and matching rules in [resource-principal prerequisites](https://docs.oracle.com/en-us/iaas/autonomous-database-serverless/doc/resource-principal.html).

2. Give that dynamic group chat inference access to the compartment used by the profile. Use the appropriate domain-qualified name for your tenancy:

```text
Allow dynamic-group <domain>/KCV_ADB_GENAI to use generative-ai-chat in compartment <inference-compartment>
```

Allow IAM changes to propagate before testing. These examples authorize inference rather than management of models or clusters; additional operations require corresponding permissions.

3. As ADMIN, run [03_resource_principal.sql](../sql/admin/03_resource_principal.sql). Run its guarded block with Run Statement, excluding the slash, and supply this owner as KCV_SCHEMA.
4. In the app's **Configure model access**, select `OCI$RESOURCE_PRINCIPAL` after the administrator has enabled it for this owner. Do not create OCI_USER_CRED for this path. For the optional manual profile alternative only, set `l_credential` to `'OCI$RESOURCE_PRINCIPAL'`. See [Select AI provider authentication](https://docs.oracle.com/en/database/oracle/oracle-database/26/selai/use-select-ai-ai-providers.html).

## Optional manual profile and diagnostic connection check

Use this section only for an explicitly chosen headless workflow or diagnosis. Normal APEX-led, SQL-first and DEV-led installation uses Deployment setup instead. Manual profile creation/registering does not write the setup model-test receipt; complete that test and enablement through the app or the owner setup API.

Edit [05_profile_worksheet.sql](../sql/schema/05_profile_worksheet.sql) locally: set `l_region`, `l_compartment` to the inference compartment OCID, `l_model` to the exact model name/identifier supported by Select AI for the chosen region and access mode, and `l_credential` to the chosen name. Run as KCV_LAB using **Run Script (F5)**. The script creates `KCV_GENAI` independently of lab tables; it does not silently replace an existing profile. It builds attributes with `JSON_OBJECT_T` and serializes to CLOB before the package call. No secret values belong in the profile script.

After the profile exists and the ordered schema has been verified, register its name for the agents. Run the following in the actual lab-owner Worksheet with **F5**:

<!-- include-sql: sql/schema/06_register_profile.sql -->

```sql
MERGE INTO kcv_settings t USING (SELECT 'AI_PROFILE' setting_key FROM dual) s
 ON(t.setting_key=s.setting_key) WHEN MATCHED THEN UPDATE SET t.setting_value='KCV_GENAI'
 WHEN NOT MATCHED THEN INSERT(setting_key,setting_value) VALUES('AI_PROFILE','KCV_GENAI')
/
COMMIT
/
```

[Script: 06_register_profile.sql](../sql/schema/06_register_profile.sql)

<!-- /include-sql -->

If an earlier version failed with `PLS-00684` for the inline `JSON_OBJECT(... RETURNING CLOB)` and `ORA-00942` for `KCV_SETTINGS`, these are separate compile errors. The block did not execute. Use the corrected profile script; defer registration until the tables exist. Do not drop credentials or recreate an existing schema to fix these errors.

Optionally run the following as KCV_LAB. **This invokes the model and can incur inference charges.** A greeting verifies access; it does not validate the graph, extraction quality or agents.

<!-- include-sql: sql/queries/00_test_genai.sql -->

```sql
SELECT DBMS_CLOUD_AI.GENERATE(
  prompt=>'Reply with a short greeting.',profile_name=>'KCV_GENAI',action=>'chat') AS response
FROM dual
/
```

[Script: 00_test_genai.sql](../sql/queries/00_test_genai.sql)

<!-- /include-sql -->

If it fails, inspect the reported error: check schema credential ownership, matching signing key/fingerprint, effective user-group or dynamic-group policies, compartment, supported model/region and database outbound connectivity. Authentication and inference remain unvalidated until a real call succeeds.

This manual diagnostic greeting does not record the deployment model-test receipt. After importing the app and running generated 03 owner binding, complete [STATUS_JSON, TEST_MODEL and ENABLE_LEARNING](deployment-setup.md#sql-first-final-readiness). Skip this optional greeting if the required setup test will provide the same access check; do not send duplicate calls merely to follow both guides. The APEX-led installer uses the guided configuration/test instead of these SQL profile steps. The v2.2 [route results and limits](scenario-validation.md) distinguish tested SQLcl execution from the unverified Database Actions walkthrough; a credential's existence is not a successful model test.

### JSON syntax error when exercising the profile

`ORA-20000` wrapping `ORA-40441` during `DBMS_CLOUD_AI.GENERATE` means JSON parsing failed inside the call. The stack alone does not identify the malformed input or response, and does not prove a signing-key or IAM failure. This is different from the profile-creation compile errors above. Do not drop the credential or rebuild the schema based on this error.

First inspect selected profile attributes, without making another model call:

<!-- include-sql: sql/queries/00_inspect_ai_profile.sql -->

```sql
SELECT attribute_name, attribute_value
FROM user_cloud_ai_profile_attributes
WHERE profile_name='KCV_GENAI'
  AND attribute_name IN ('provider','region','model','oci_apiformat','credential_name')
ORDER BY attribute_name
/
```

[Script: 00_inspect_ai_profile.sql](../sql/queries/00_inspect_ai_profile.sql)

<!-- /include-sql -->

For this lab's on-demand path, use the supported Select AI model name/identifier, not an assumed model-catalog OCID. The working deployment used `openai.gpt-6.1-terra`; availability and support must be checked for your tenancy and region. Check the exact identifier, region and whether the selection is an on-demand model or a dedicated endpoint. Oracle's [Select AI OCI examples](https://docs.oracle.com/en-us/iaas/autonomous-database-serverless/doc/select-ai-examples.html) show `oci_apiformat` values `GENERIC` for Meta Llama and `COHERE` for Cohere. A missing or incorrect model API format is a configuration item to investigate, not a confirmed explanation for every `ORA-40441`. Match the selected model and current Select AI support before changing attributes; do not guess a format for another model family.

When retiring the temporary lab, drop only its dedicated stored credential after checking dependencies. Removing the stored copy does not revoke your OCI API key. Revoke an OCI key only if it was created solely for this lab and is no longer used elsewhere; see [cleanup](cleanup.md).
