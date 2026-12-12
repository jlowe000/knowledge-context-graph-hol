# Knowledge Context Explorer: use it and understand it

This **v2.3.0 package** adds optional personal reflections beside saved answers, with retained version history. Journal lets you revisit one saved personal conversation and its evidence. Start with the [package requirements](db/verification/release-v2.3-paths-validation.json) and [acceptance-evidence guide](docs/scenario-validation.md). Package contents and requirements do not establish observed installation results or publication approval; obtain the matching acceptance record and limits separately from the publisher or facilitator.

| Your goal | Start here | What you need |
| --- | --- | --- |
| Try your own learning question | [My Contexts](labs/my-contexts/my-contexts.md) | A facilitator-provided app URL and individual app login |
| Understand the supplied collection as a developer | [Developer learning lab](labs/understand-collection/understand-collection.md) | A deployed sample and authorised owner Worksheet access |
| Install through App Builder | [APEX-led clean installation](docs/apex-led-installation.md) | A prepared supported ADB/workspace and application ZIP |
| Install using Database Actions | [SQL-first clean installation](docs/fresh-serverless-deployment.md) | Administrator and project-owner Worksheet access |
| Upgrade a supported v2.2.0 installation | [Choose the upgrade route](docs/installation-paths.md) | Existing identities, saved work, maintenance window and recovery preparation |
| Build your own adaptation | [DEV-led guide on dev](https://github.com/jlowe000/knowledge-context-graph-hol/blob/dev/docs/build-your-own.md) | The separate source, migration and build environment |

**Using an existing app needs no OCI account, database login, SQL or local tooling.** Choose [your learning path](docs/learning-paths.md). Release is for app users and developers learning this supplied collection; dev is for changing its implementation.

## Three deployment experiences

- **APEX-led:** an administrator prepares ADB and the workspace; the installer imports the supplied application ZIP through App Builder, installs its Supporting Objects and completes guided setup. The ZIP contains backend installation and compilation steps, not credentials or saved learner data.
- **OCI / DBA-led:** use supplied SQL through Database Actions for static schema and app installation, then bind the owner and use the app's Deployment setup for credentials, model and runtime readiness. No Python, SQLcl, Liquibase client or local wallet is needed.
- **DEV-led:** change sources, ontology, APIs, UI or migrations using dev's own tooling and validation. Those tools are not required to use or deploy this package.

All three experiences use the runtime app's **Deployment setup** for normal credential/profile configuration after import and binding. They retain their distinct schema/application installation tools. A native APEX workspace-administrator installer account is separate from learner accounts; manual owner SQL remains an optional headless/diagnostic alternative.

Choose [clean installation or upgrade within the intended experience](docs/installation-paths.md). Do not combine Supporting Objects installation with a second SQL-first schema installation.

## What you can experience

Create an owned context or explore a fictional sample. Ask a question, inspect connected sources and answer lineage, refine your objective or learning focus, and record a note or proposed next step. Save multiple conversations, explicitly adopt revised context and reopen historical evidence after signing in again. In an owned conversation, [Journal](labs/my-contexts/my-contexts.md#task-6-review-one-conversation-in-journal) lets you review saved turns and notes without generating another answer. Choose **Reflection and history** beside a saved answer to record your own interpretation, edit it as a new version and revisit earlier wording. This is optional and does not change the answer, its evidence or the conversation's adopted context. Context-level Observations remain separate notes and proposed next steps. Local semantic search is optional; the app labels keyword-only matching when its embedding model is unavailable.

Developers can inspect the source/version/evidence model, follow native SPARQL retrieval and exercise the SQL APIs. The [architecture](docs/architecture.md) explains how APEXlang, SQL/PLSQL, the graph and model calls fit together.

## Included material

- Public research catalogue, attributed editorial summaries, ontology and three fictional contexts; coverage is recorded in `generated/build-report.json`.
- APEX-led ZIP with Supporting Objects, SQL-first ordered schema parts, new/same-ID app installers and standard SQL app export. See the [artifact selector](docs/installation-paths.md#use-one-matching-package).
- [Pinned GitHub dataset loader](docs/github-dataset-load.md) and SQL fallback.
- Separate user, developer-learning, administrator and installation guides.

The [dataset](docs/release-dataset.md) contains attributed editorial summaries, not verbatim PDF extraction or private runtime records. The collection is loaded during setup; personal graphs, conversations, credentials and app accounts are not distributed. Keep the approved public dataset commit and manifest hash together; a local build is not a new published GitHub dataset URL. Catalogue-only references remain discovery links; public access does not transfer copyright.

## Validation and limitations

The [validation guide](docs/scenario-validation.md) explains the required installation routes, matching external acceptance evidence and historical results. SQLcl execution does not establish a Database Actions walkthrough. Historical v2.2, v2.1 and v2.0 results retain their own artifact scope. Confirm the exact package, active collection, readiness and search mode; import success or a displayed version alone does not verify the learner experience.

New-database provisioning, first Java enablement/restart, performance, accessibility and human learning require their own evidence; they are not established by preparing these guides. Finite privacy checks do not prove every platform log excludes private input. If a bare context-overview link fails after sign-in, open **My Contexts** and select the context again. See [recovery](docs/deployment-recovery.md) before retrying interrupted work.

## Licence

Copyright (c) 2026 Jason Lowe. Original work is under [MIT](LICENSE.txt). Third-party material retains its terms, including Oracle LiveLabs UPL material, Font APEX assets and reused public file-list metadata under Apache 2.0. Keep [NOTICE.md](NOTICE.md) and applicable `third-party/` notices with redistributed packages. See [cleanup](docs/cleanup.md) before retiring an installation. No WMS metadata or other upstream workshops are included.
