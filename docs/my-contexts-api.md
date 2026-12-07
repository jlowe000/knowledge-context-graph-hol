# My Contexts API, saved-conversation journal and reflections

The **2.3.0 development source** adds optional versioned reflections on one exact saved assistant answer in an owned personal conversation. The existing Journal is included in the published 2.2.0 learner release; reflections are a new source candidate with additive [schema migrations](database-migrations.md). Native compilation, scoped reflection persistence and lifecycle checks, selected authenticated flows, and SQLcl/Liquibase clean installation, upgrade and repeat verification passed within the [validation scope](#validation). Query performance, App Builder ZIP installation, Database Actions UI transport and human comprehension remain unverified. Earlier records below apply only to their tested versions; no 2.3.0 release or matching native export is established here.

The C3/R7 source adds [local hybrid context search](context-search.md) and objective previews to the personal journey; its [native search and scoped browser checks passed](../db/verification/context-search-validation.json). The [deletion record](../db/verification/context-delete-validation.json) retains R5's successful native upgrade/repeat and runtime tests with permanent-delete browser confirmation still pending. Earlier [fresh deployment](../db/verification/fresh-dev-validation.json) and [R4](../db/verification/c3-r4-validation.json) records retain their own scope. Capabilities describe permitted actions, not a promise that every input is valid or every generated answer is correct.

## Storage and identity

`KCV_PERSONAL_CONTEXTS` stores the owned draft and ready-head reference separately from the public dataset. `KCV_CONTEXT_REQUESTS` stores transactional draft/lifecycle receipts. `KCV_PERSONAL_OPERATIONS` journals graph publication, model boundaries and other personal actions; `KCV_CONTEXT_ATTACHMENTS` authorizes a durable conversation in the current authenticated session. Personal revisions, turns, observations, receipts and attachments are runtime records, never public dataset/export supporting data.

`KCV_REFLECTION_VERSIONS` stores one immutable row per accepted reflection version. One chain belongs to an application `session_id` and exact saved assistant `answer_turn_id`, with the answer's recorded revision and nullable captured execution reference. It stores the learner's wording once, version/expected-version numbers, a scoped request token and server save time. It does not copy the answer, evidence body or context. These versions are private runtime records, excluded from public datasets and installer supporting data.

`KCV_CONTEXT_SEARCH_CHUNKS` stores private, derived text segments, content hashes, model keys and optional 384-dimensional vectors. Its foreign key cascades deletion from the owning context. Search filters by the authenticated owner before ranking; stale content/model keys cannot contribute semantic results. Saves, copies, duplicates and publication refresh this material within their existing transaction. A schema owner can explicitly rebuild it outside APEX; it is never included in the public dataset.

`KCV_ACCESS` derives APEX ownership from the workspace, application and native APEX account ID. The authentication scheme's post-login callback `KCV_ACCESS.CAPTURE_IDENTITY` pins that account ID in the protected, application-scoped `KCV_AUTH_ACCOUNT_ID` item. Every read/write requires the pin to match the current native account ID. Missing or mismatched pins fail closed; reads never populate the item. A stale session therefore cannot become a newly created account that reused the same username. Existing sessions must sign out/in after this authentication change.

A display name or client-supplied field is never ownership. The current authentication scheme must remain Oracle APEX Accounts for this implementation; a different scheme needs a deliberate identity adapter. The [APEX user-ID API](https://docs.oracle.com/en/database/oracle/apex/24.2/aeapi/GET_USER_ID-Function.html) operates specifically on the native account repository. The native lifecycle acceptance also exercises rename, deletion/recreation and old-session replay; actual browser sign-in remains a separate acceptance layer.

The lab-owner SQL Worksheet uses a separate database-principal scope. Its drafts do not become APEX-user drafts. A shared application login remains one identity. A database administrator retains normal access to database records.

## Call contract

The following `KCV_PERSONAL_CONTEXT_API` functions return CLOB JSON. Read functions can be used by native reports through `JSON_TABLE`. Mutations run from PL/SQL form processes and commit their own work; do not invoke them in a SQL `SELECT` or combine them with unrelated uncommitted work. Journey operations below include procedures and a start function returning a conversation ID.

| Function | Inputs | Output |
| --- | --- | --- |
| `list_contexts` | Optional status, query up to 200 characters, owner-checked cursor ID and limit 1–50 | Empty query: recent owned contexts. Populated query: title/saved-detail keyword and local semantic ranking, `contexts`, nullable `next_cursor`, `search_mode` and `search_notice`. |
| `get_context` | Owned context ID | Summary, draft, ready context when present, `has_unapplied_changes`, selected topics, pinned base graph, provenance and actual capabilities |
| `topic_options` | Optional owned context ID; omitted uses the current collection | Eligible topic labels and base graph, using relational metadata only |
| `save_draft` | Context ID or null for create, title, body, expected draft version and request token | Saved context; version increments on update |
| `duplicate_context` | Owned source ID, new title and request token | New draft, copy provenance; no copied conversations/history |
| `copy_sample` | Available sample ID, title and request token | New draft with question/purpose/topics as suggestions; identity, constraints and background omitted |
| `archive_context`, `restore_context` | Owned ID, expected version and request token | Updated lifecycle; restore returns the prior Draft or Active state |

Draft body allows `question`, `objective_clarity`, `objective`, `person`, `role`, `organisation`, `known_situation`, `learning_purpose`, `time_horizon`, `unknowns`, `constraints` and `topic_preferences`. Clarity is `unknown`, `emerging` or `defined`; constraints and unknowns are arrays of single-line text, at most 20 entries of 500 characters each. Embedded CR/LF is rejected so the native one-item-per-line editor preserves item boundaries. Topic preferences map exact eligible labels to weights 1–10; weights are not retrieval rankings. `selected_topics` is a presentation projection of the saved preferences, not an extra graph lookup. The total submitted body is limited to **16,000 UTF-8 bytes**, with smaller per-field character limits enforced by the API. The exact byte check converts a temporary CLOB/BLOB; it does not approximate the size by truncating a string. This bounds native editor buffers for multibyte input. Saving an incomplete draft is allowed. It may generate local search embeddings but makes no chat/GenAI request.

List rows include `objective_preview`; whitespace is normalized and objectives longer than 240 characters use 237 characters plus `...`. A populated search also supplies `match_reason`. `search_mode` is `HYBRID`, `PARTIAL` or `KEYWORD`, with a user-visible notice explaining semantic coverage. A blank browse has no semantic query and uses update-time ordering. Search reads perform no DML or commit; the APEX page calls the list API once per request and reuses its protected request-only CLOB for the report and cursor controls.

Ranked cursors describe current results, not a durable snapshot. An owned, available cursor that stops matching resets to the first page with a notice; a deleted, deleting or foreign cursor is rejected. See [search selection and maintenance](context-search.md) for ranking, literal token handling, model prerequisites and fallback behavior. Conversation text and historical answers are not part of this search document.

An Active context's pending draft is stored separately from its ready revision. Saving an incomplete edit does not disable ready work or change a conversation. Applying a reviewed complete draft creates a new immutable revision and advances the context head. Public graph data and original answer records are untouched.

## Permanent context deletion

`KCV_CONTEXT_DELETE` checks the authenticated owner independently of the ordinary content gate. Its `status(context)` returns `NONE`, `PENDING` or `DELETED`; missing/unowned IDs remain unavailable. `preview(context)` returns the owned title, saved-work counts, expected version/head and an inventory digest. For a pending deletion it returns the saved cleanup receipt so the explicit retry can use the same request identity.

Call `delete_context(context, expected_version, expected_head, preview_digest, request_token)` from a PL/SQL submit process only after confirmation. It returns CLOB JSON. The initial request locks and rechecks the context and its conversations, rejects running/uncertain work or a stale review, then commits a deletion fence and resource manifest before native cleanup. Native RDF/Select AI calls can commit independently; this is not one rollbackable transaction. A pending result means cleanup must be resumed explicitly, not that deletion completed. Completed retries return the minimal saved receipt without recreating content.

The journal and resource manifest are `KCV_CONTEXT_DELETIONS` and `KCV_CONTEXT_DELETE_RESOURCES`. Pending contexts reject normal reads and writes and remain visible in the library only as deletion-status summaries. Completion removes the owned context's application rows and associated private resources, scrubs its title from the deletion receipt, and replaces earlier draft-operation response bodies with minimal `DELETED` markers. Public knowledge and independently copied contexts remain. Service/provider audit records and backups are outside this API's erasure claim. Archive remains the reversible alternative; see the [manual deletion checks](my-contexts-manual-test.md#delete-an-owned-context).

For the 2.3.0 reflection candidate, preview counts include `reflection_versions`: every stored version, including earlier wording. All version identities, text digests and reference/token metadata participate in the inventory digest. An accepted save after preview invalidates that preview; an exact replay adds no row and does not change it. Confirmed cleanup removes all versions, their anchor references and request tokens before removing the conversation and answer rows. No reflection body is copied into a general operation receipt. There is no individual-reflection removal API; removing its context also removes other owned work in that context. Deleting stored data does not undo a person's learning, and these rules do not extend the external-erasure claim above.

## Publication and durable conversations

`KCV_PERSONAL_JOURNEY` supplies these operations. Every personal ID is checked against the authenticated owner; opening a saved conversation also creates an attachment for this application session. Reopening is read-only with respect to the selected revision and does not run the model.

| Operation | Contract and result |
| --- | --- |
| `preview(context, version, session?, collection?, body?)` | Validates a complete candidate with a question and at least one eligible topic. Returns a ten-minute preview containing token, before/after values, expected draft/head, collections and notice. Optional `body` supports resolving topics when changing collections without first replacing the saved draft. |
| `get_preview(context, token)` | Reads the owned saved preview. It does not publish or refresh its lifetime. |
| `apply_preview(context, token)` | Verifies the reviewed draft/head and optional conversation revision, builds/verifies an RDF overlay, then atomically publishes the ready revision. Replaying an applied token returns that revision. Returns status/revision and model-refresh status when an initiating conversation was supplied. |
| `start_conversation(context, token)` | Requires an Active context. Creates a durable conversation pinned to the ready head and returns its session ID as `VARCHAR2`. A replay returns the same conversation. |
| `open_conversation(session)` | Owner-checks and attaches the saved conversation to this authenticated session. Does not silently adopt the latest head. |
| `adopt_head(session, expected_revision, token, expected_head)` | Explicitly moves this conversation to the head the user reviewed. Both pinned revision and target head must still match. Earlier turns remain unchanged. |
| `collections(context)`, `collection_topics(context, collection)` | Returns ready collection options and the selected collection's eligible topic vocabulary. |
| `conversations(context, before?)` | Array of up to 20 conversations, newest first; use the last session ID as the next cursor. |
| `history(session, before?)` | Up to 20 turns from the latest or requested earlier window, returned in ascending recorded turn-ID order; use the lowest displayed turn ID as the next cursor. |
| `observations(session, before?)` | Up to 20 observations, newest first; use the lowest displayed observation ID as the next cursor. |
| `revisions(context, before?)` | Up to 50 revisions, newest first; use the last revision ID as the next cursor. |
| `operations(context)` | Inspect unfinished publication/model operations and running/uncertain answers. It does not perform recovery. |
| `recover_operation(context, token)` | Explicitly abandons an interrupted journal operation only after acquiring the worker locks. It neither publishes an orphan graph nor deletes provider state. |
| `recover_response(session, execution)` | Explicitly abandons the matching interrupted answer, releases its lease and marks model state for refresh. It does not cancel or resubmit the provider request. |

The current native UI publishes from the overview without an initiating conversation. Therefore **all existing conversations remain pinned** after Apply; use **Use the latest ready revision** in a conversation to adopt explicitly. Changing collection/topics requires **Refresh preview for selected collection and topics**, inspection of the new before/after values, then **Apply reviewed context**. A stale preview is rejected.

`KCV_SCENARIO.ASK(session, message, mode, token)` handles personal answers and preserves the explicit sample route. `OBSERVE(session, method, observation, next_step, token)` saves a revision-linked observation. The personal editor uses the full preview/apply API; legacy sample `STAGE_CHANGE`/`APPLY_CHANGE` rejects personal sessions. `KCV_APEX.DISPATCH` validates an attached session before conversation actions and routes history, observations, evidence and answer traces through the same authorization boundary.

## Read-only journal projection

**Journal** displays saved conversation turns separately from saved notes and proposed next steps. Each family has its own window of at most 20 records. **Earlier turns** or **Earlier notes** uses the lowest displayed ID as that family's cursor; **Latest turns** or **Latest notes** requests a fresh first window. Turns appear in ascending turn-ID order within a window; notes appear in descending observation-ID order. These IDs order records within their own family and do not establish a shared chronology. History payloads do not supply dates or explicit question/answer pairing, so the journal does not infer either from adjacent records.

Entering or refreshing Journal and using any page control makes fresh authorized reads. The server checks ownership, authenticated attachment and current context availability, and validates each cursor inside the selected conversation. A cursor from another conversation is invalid even when both conversations have the same owner. An exactly full final window may need one empty Earlier request to establish the beginning; after that successful read, the last nonempty window remains visible and Earlier is disabled. Loaded rows are not a total-history count.

**Open saved answer evidence** requests the saved `trace` for the selected conversation and assistant turn every time. `KCV_TRACE.RESPONSE_TRACE` resolves the assistant turn and saved execution within that conversation. It preserves the recorded answer, revision, captured question/context and evidence; later context adoption does not replace them. Reopening never calls `ask`, current evidence retrieval or regeneration as a fallback. Opening the conversation itself still establishes the existing authenticated attachment and may commit that attachment; “no model request” does not mean zero database writes.

An authorized legacy answer may have no captured trace. Its permitted saved text and revision remain available with a capture-gap notice. A denied, missing or unavailable target instead clears scoped content and shows generic recovery guidance without target details. Switching conversations, denial or closing a pending explanation invalidates late responses so they cannot repopulate the old view. Archived contexts remain readable under the existing lifecycle; pending/completed deletion blocks ordinary content reads. This read-only journal projection adds no per-source withdrawal policy or journal-specific retention setting. The separate reflection versions inherit the context lifetime described below.

Returned/supplied evidence, matched citations and learner review are different facts. Partial or unavailable citation parsing cannot support a definitive “not cited” claim. Historical access requests and learner-confirmed review are not recorded here; opening a source link does not establish that it was read. Notes and proposed next steps are learner records, not verified outcomes or completed actions. The journal covers available saved records and captured traces, with gaps and an unknown collection start; it adds no activity telemetry, persistent journal copy, cross-conversation view or export.

## Optional answer reflections and version history

The [learner steps](my-contexts-manual-test.md#add-a-reflection-to-a-saved-answer) open **Reflection and history** from an exact saved assistant answer in Conversation or Journal. This separate dialog leaves saved-answer evidence read-only. Existing observations remain conversation notes and proposed next steps, without reflection-version semantics. Neither family verifies a learning outcome or completed action. A reflection does not change context adoption, rewrite an answer or invoke the model.

The maintained package is [KCV_REFLECTIONS](../sql/extensions/27_reflection_api.sql), with storage defined in [26_reflection_objects.sql](../sql/extensions/26_reflection_objects.sql). Both functions return CLOB JSON. Invoke the mutating function from a PL/SQL process, not a SQL SELECT; it commits its accepted row and must not be combined with unrelated uncommitted work.

| Function | Parameters | Result |
| --- | --- | --- |
| `history` | `p_session`, `p_answer_turn`, optional `p_before_version` | Exact-answer history, current version, read-only state, captured-evidence availability and next cursor |
| `save_reflection` | `p_session`, `p_answer_turn`, `p_expected_version`, `p_body`, `p_request_token` | Accepted version identity and server time, replay flag and current head number |

The existing authenticated `KCV_EXPLORER` callback routes these actions through [KCV_APEX](../sql/extensions/05_apex_api.sql):

| Action in `x01` | Request fields | Successful response |
| --- | --- | --- |
| `reflections` | `x02`: saved application-conversation `session_id`; `x03`: saved assistant turn; optional `x04`: before-version cursor | `ok: true`, `reflection` |
| `save_reflection` | `x02`: saved application-conversation `session_id`; `x03`: saved assistant turn; `x04`: expected version; `x05`: text; `x06`: request token | `ok: true`, `saved_reflection` |

`reflection` includes `session_id`, `answer_turn_id`, `answer_revision_id`, nullable `execution_id`, `evidence_availability` (`RECORDED` or `LEGACY`), `read_only`, `current_version`, `versions` and `next_before_version`. Each version includes `version_id`, `version`, `body`, timezone-bearing `recorded_at` and `request_token`. `saved_reflection` includes the session/answer, accepted version identity/number/time, `replayed` and `current_version`; it need not echo text.

History contains at most 20 versions, newest first. An eligible answer with no reflection returns current version 0 and an empty array. The next cursor is the oldest returned version when earlier rows exist, otherwise null. A supplied cursor must identify a version of this exact answer in this exact conversation. Version order remains authoritative if timestamps coincide. This is a separate record family, not a merged timeline with legacy turns or notes.

Text must contain a non-whitespace character and be at most 4,000 database characters. Accepted wording is stored and compared exactly, without trimming. The browser's 4,000-character ceiling can be stricter for supplementary Unicode characters. Text remains inert in current, history and conflict views. The saved application-conversation `session_id` and assistant turn identify the anchor. This durable conversation ID is distinct from the authenticated APEX session and the mutable provider `conversation_id`. Neither of those IDs, an answer text match, the current adopted revision nor a client-supplied owner can substitute for the saved anchor. Legacy answers without captured provenance remain eligible with `LEGACY` evidence availability. Incomplete-answer warnings and trace gaps remain unchanged; current evidence is never substituted.

### Save, retry and conflict

An initial save supplies expected version 0; an edit supplies the freshly read current version N and appends N+1. Accepted older versions remain unchanged. Request tokens contain 16 to 40 ASCII letters, digits, underscores or hyphens and are scoped to the saved application-conversation `session_id`. Use a fresh token for each deliberate new operation. Tokens are retry metadata, not authorization.

| Condition after access and anchor checks | Result and recovery |
| --- | --- |
| Same token, answer, expected version and exact text | Return the original accepted version with `replayed: true`; no new row |
| Exact replay after a later version exists | Return the accepted older identity and newer `current_version`; reread history before presenting the current head |
| Same token with changed answer, expected version or text | `REQUEST_TOKEN_REUSED`; no original payload or other-answer metadata |
| New token with stale expected version | `STALE_VERSION`; no insert or consumed token. Read latest and let the learner deliberately continue editing |
| Transport failure or incomplete response | Outcome remains uncertain. Keep the exact frozen attempt and explicitly retry it unchanged, or read saved history to reconcile it |

A read can confirm an uncertain save only through its exact authorized request-token match, not a matching body. Absence from a bounded page does not prove failure. The client rereads history after an accepted save and distinguishes accepted version N from current version M. It never merges, overwrites or retries a write automatically.

Every read, page, save and accepted-token replay rechecks authenticated ownership, attachment, exact-answer identity and current lifecycle. The package uses the existing conversation/context locks and releases acquired locks on success and error. Archived contexts allow history reads and deny saves, including replays, until restored. Pending deletion denies ordinary reads and writes. Unavailable or foreign targets return generic errors with no reflection or provenance payload.

Drafts, pending attempts and retry details stay in active-page memory. Closing can discard them but cannot undo an in-flight server save. Conversation changes and denied/deleting scope clear text, history, cursor, draft and pending tokens; late responses cannot repopulate the old scope. No browser storage, export, model prompt or learning score is added. The [validation results](#validation) cover selected native locking, persistence and purge cases; they do not establish every race or external-copy removal.

## Evidence and model continuation

Topics and the pinned collection select evidence by topic union. Weights do not rank retrieval. Question, objective, identity/background, unknowns and explicit constraints frame the answer; they do not become extra graph filters. State/evidence packets separate `selection_context` and `interpretation_context`. A response trace keeps the captured context, source metadata, actual retrieval output and citation matches for that answer, even after refinement or a collection update.

For `question`, application code retrieves and durably records evidence against the execution's pinned revision before calling the model. It passes that exact `evidence_packet` to `KCV_GROUNDED_TEAM`, whose answer task has no tools and interprets the supplied packet. Retrieval therefore does not depend on the model choosing a tool, including after provider-history expiry or revision adoption. `propose_change` retains `KCV_EXPLORER_TEAM`; earlier teams remain available. Each request also includes the server-pinned `current_context`, `context_revision` and learning-focus semantics. That learner-supplied frame takes precedence over historical continuation or model memory; it is not verified source evidence.

After installing the migrated v2 code and configuring the model profile, a fresh owner runs [03_scenario_agents.sql](../sql/extensions/03_scenario_agents.sql) once to register the scenario teams. An owner with existing scenario registrations instead runs [16_refresh_grounded_answers.sql](../sql/extensions/16_refresh_grounded_answers.sql) after the R4 migration. That repeatable upgrade creates or refreshes the grounded task and creates its team if absent, preserving conversations and earlier teams. When run before any QA registration, it reports that registration is deferred; the later fresh registration remains required. Do not repeat the fresh `CREATE_*` registration script over existing agents. The earlier script 15 configures the R3 route and does not install the R4 grounded task.

`COMPLETED` requires a successful expected event with the correct origin: `EVIDENCE` from `APPLICATION` for a question, or `PROPOSAL` from `AGENT` for a proposed change, with no unsuccessful recorded events. A returned model message without that support remains `INCOMPLETE`, preserving its raw text for inspection. The app displays **Exploration incomplete** and initially collapses that text, including when the conversation is reopened. There is no automatic inference retry. This execution check does not establish that every generated claim is correct; citations, qualifications and relevance still need review.

`KCV_RESPONSE_TOOL_CALLS.CALL_ORIGIN` distinguishes new `APPLICATION` retrieval events from `AGENT` tool calls. Existing rows receive `LEGACY`; the trace JSON omits `origin` for those rows instead of inventing a trigger for historical evidence. The lineage view labels them as historical events with an unrecorded trigger. `KCV_RESPONSE_RUNS.MODEL_STARTED_AT` records the boundary immediately before model dispatch and is included in trace JSON only when present. It does not prove that a remote provider received or completed the request. Existing answer/context/evidence records are retained.

Model conversations use seven-day retention. `ensure_model` checks actual registered model state before a personal answer and creates a replacement when needed. The application transcript remains durable. The supplied continuation is bounded to the newest eight turns, at most 1,500 characters per turn and 8,000 characters in total; it records truncation and historical revision flags. This exact payload is captured with the response. It does not describe or recreate hidden provider history. `KCV_MODEL_BOUNDARIES` records replacements; reopening a page alone does not create a model call.

Further learning-loop work and evaluation of the Explorer remain outside this reflection increment. Observations here are user-reported records; they do not automatically change context, validate source truth or publish into the knowledge graph.

## Retry and error behavior

Draft/library mutations use 16–80 character safe tokens. Personal journey actions and personal ask/observe use 16–40 character safe tokens; use a fresh 32-character token per distinct action for either API. Allowed characters are letters, digits, underscores and hyphens. Replaying a completed action with the same payload returns its recorded result; changing the payload with that token fails. Do not manufacture a new token merely to bypass an uncertain request.

If evidence preparation fails before model dispatch, the attempt is recorded as `FAILED`, its execution lease is released, and `ORA-20174` reports that no model request was made. The saved conversation remains available; no assistant answer is invented. After reviewing the failure, the user may deliberately submit a new attempt with a new token. Replaying the failed token returns the recorded failure rather than issuing another model request. This differs from a submitted request with an uncertain outcome, which still requires explicit recovery before another action.

Zero-wait advisory locks bound contention. Ordinary draft mutations commit the change and receipt together. RDF/model operations have durable journal phases because platform calls can commit; publication changes the ready pointer only after graph verification and version checks. Archive refuses pending answers and unfinished build/publication work. Archived contexts remain readable and reject new writes until restored.

A personal model failure after submission is **uncertain**, because the provider may have processed it even if the result was lost. The answer lease remains until explicit recovery; the browser only refreshes status after an error and never automatically retries the model call. Review unfinished operations from the context overview, abandon only an interrupted operation, then deliberately start a new action. Recovery cannot acquire a live worker's lock. Completed historical evidence is retained.

List cursors are reauthorized on every call. A changing library can move rows between pages; it is not a frozen snapshot.

| Oracle error | Stable prefix | Meaning |
| --- | --- | --- |
| `-20174` | Failed attempt message | Evidence preparation failed before dispatch, or a failed request token was replayed; review the failure and deliberately start a new attempt. No automatic retry occurs. |
| `-20240` | `NOT_AUTHENTICATED` | Sign-in/native account or the lab-owner Worksheet is required |
| `-20241` | `CONTEXT_UNAVAILABLE` | Generic missing/unowned context, including cursor and copy targets |
| `-20242` | `STALE_VERSION` | Reload before editing or changing lifecycle |
| `-20243` | `CONTEXT_ARCHIVED` | Read-only until restored |
| `-20244` | `VALIDATION_ERROR` | Invalid input, shape, status, length or request token |
| `-20245` | `REQUEST_TOKEN_REUSED` | Same token was supplied for different action/content |
| `-20246` | `OPERATION_IN_PROGRESS` | Another worker holds the lock or an earlier operation needs review; do not blindly resubmit |
| `-20248` | `CONTEXT_DELETING` / `DELETE_PENDING` | Cleanup has started; use its deletion-status/retry flow rather than ordinary content actions |
| `-20249` | `DELETE_SCOPE_ERROR` | A private cleanup resource does not satisfy the ownership/reference checks; deletion must not remove an unrelated resource |
| `-20247` | `INVALID_TOPIC` | Label is not an eligible topic in the pinned collection |

Native page processes display safe validation errors. Do not expose owner IDs or private backtraces in user-facing messages. Personal-conversation routes reuse this authorization model while retaining the original sample-session rules.

## Validation

For the 2.3.0 reflection candidate, isolated native verification passed exact and legacy answer anchors, immutable wording across 22 versions, scoped pagination, replay and stale-version rejection, archive/restore, ownership and deletion fences, preview invalidation, complete version/reference/token purge and preservation of another context. A separate two-session probe checked busy read/write rejection, one accepted version, a stale contender and exact replay. [SQLcl/Liquibase installation, upgrade preservation and repeat results](database-migrations.md) are separate from these functional checks.

Authenticated browser coverage combines retained checks of unchanged successful paths with targeted checks of the corrected client; it was not one uninterrupted run. Optional skip, inert synthetic markup, save/edit/reopen, legacy evidence and 21-version paging passed on the unchanged paths. Later checks exercised the corrected rejected-response handling through conflict and deliberate rebase, deliberately lost-response exact retry, both accounts' own paths, bidirectional foreign/mismatched-answer denial, and keyboard Escape/focus return. Exact native postflight preserved seven primary versions and original answers without a new response or context-adoption change.

The browser exercised archive, read-only history, restore and deletion preview before the observed successful deletion. Independent native checks confirmed removal of both lifecycle versions and their selected references/tokens. A fresh authenticated deleted-handle read returned a generic unavailable envelope without protected content. This does not reconstruct an unobserved immediate post-delete screen or claim erasure of external backups.

Use the [local developer checks](development.md#check-reflection-source-locally) and [user-flow review scenarios](my-contexts-manual-test.md#reflection-review-checks) when changing the candidate. The earlier single-block installation failure and interrupted browser/helper attempts retain their original outcomes; later qualified results do not turn those attempts into passes. These finite checks do not establish every concurrency/network schedule, performance, accessibility certification, human comprehension, adoption or learning. App Builder ZIP installation and Database Actions UI transport remain unverified for this candidate. Historical results below retain their earlier scope.

The R4 native schema upgrade, grounded-task registration, APEXlang validation/import and 29 component parse checks passed. The independent browser expiry/follow-up and fail-before-dispatch test passed; initial/adopted native answers passed while the strict native expiry answer failed JSON/citation parsing. See the [R4 record](../db/verification/c3-r4-validation.json) for the retained failure and remaining coverage. `integration-test/verify_personal_journey.sql` is the isolated native journey harness; the [manual candidate review](my-contexts-manual-test.md) covers the corresponding UI outcomes. Neither a test file nor an earlier candidate record establishes a current pass.


`integration-test/verify_my_contexts.sql` is an executable native SQL test restricted to an isolated test schema. It covers draft creation/editing, idempotent replay, changed-token rejection, stale edits, input allowlisting, duplication, pagination, archive/restore, foreign-owner filtering and absence of graph/model side effects. It does not substitute for actual APEX authentication, rename/recreation or browser acceptance. Record compilation and native results separately from source checks.

`integration-test/verify_my_contexts_apex.sql` uses two existing native accounts and `APEX_SESSION.CREATE_SESSION` in the isolated test app to exercise the stable principal and cross-session/cross-account API rules. The privileged harness explicitly calls the post-authentication capture procedure after creating each new session; an HTTP user cannot call it directly. It accepts only app ID/account-name binds, never passwords. This is a server-side identity harness; actual browser login/relogin remains separate. Both native scripts remove only their own synthetic records after success.

`integration-test/verify_my_contexts_identity_lifecycle.sql` is an optional ADMIN-only test restricted to the disposable `KCV_V2_TEST` workspace and `KCV_V2_A` account. It renames and deletes/recreates that test account with an unprinted database-generated password, proves access continuity after rename and isolation after recreation, and attempts old-session replay. It must never be run against a learner account. The separate browser test account is untouched.

`integration-test/verify_my_contexts_samples.sql` additionally requires the public sample dataset in that isolated schema. It tests Alex/Sam/Casey copies, visible topic suggestions, cleared fictional assumptions, replay behavior and unchanged source JSON. The empty-schema draft test does not establish sample-copy acceptance.

The three `integration-test/verify_my_contexts_contention_*.sql` scripts exercise two independent SQLcl sessions, rather than reentrant locking in one session. Bind the same fresh `v2_cross_` plus 32-hex-character token as `KCV_TEST_REQUEST_TOKEN` in both sessions. Start `hold` in session A, run `busy` in session B after `HOLD_READY`, and run `replay` after `HOLD_RELEASED`. Session A holds the synthetic request lock for 30 seconds. Session B must return `OPERATION_IN_PROGRESS` within two seconds and leave no receipt or draft; after release, the request must succeed and replay exactly one draft. The final script removes that fixture. Use only an isolated test schema.
