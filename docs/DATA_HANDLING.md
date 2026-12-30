# MALTERA BLACKLIST — Data handling map

> Internal engineering and legal-review document. This is not a published privacy notice, legal advice, or a statement that the service is compliant in any particular jurisdiction. Obtain qualified legal review before accepting real reports.

## Purpose and boundaries

MALTERA BLACKLIST helps participating Telegram communities exchange narrowly scoped, moderator-reviewed incident alerts. It does not scan all Telegram chats, retrieve full member lists, or establish a person's real-world identity. Telegram IDs identify Telegram accounts only and are not proof of identity, intent, or guilt.

Observations begin only after the bot is installed and only from Telegram updates the bot can receive. Observation rows store Telegram IDs and timestamps, not usernames or display names. Coverage is therefore incomplete and time-bounded.

## Data categories and sources

| Data | Source | Operational purpose |
|---|---|---|
| Telegram user ID | Telegram updates and community submissions | Identify an account involved in an incident or observed in a participating community |
| Community chat ID, title, username and bot/admin state | Telegram bot membership/admin updates | Route alerts and enforce community-level permissions |
| First/last observation timestamps and event source | Accessible Telegram message/member updates | Record that an account was observed in a participating community |
| Incident category, description, public summary, status and submitter ID | Community admin/moderator submission and central review | Review and distribute approved incident notices |
| Evidence file bytes, media type, SHA-256 and uploader ID | Authorized incident evidence uploads | Support central moderation and appeals |
| Appeals, review decisions and moderator notes | Submitters, affected account holders and network moderators | Contest, review, correct or revoke an incident |
| Alert state, attempts, destination community and Telegram message ID | Delivery worker and Telegram API | Deliver, retry, correct and audit alerts |
| Audit events, rate-limit events and privacy requests | Application operations | Security, abuse prevention, accountability and rights-request handling |

## Access boundaries

- Community administrators and moderators manage only communities where they are authorized.
- Assigned network moderators review their cases and access only the case material assigned to them. Network admins, senior moderators and super administrators retain oversight access. A report submitter cannot review, resolve, or revoke their own incident, and a privacy requester cannot approve or reject their own request.
- Super administrators manage network roles and access the central audit log.
- The API uses Telegram WebApp `initData` verification for user sessions and a separate internal secret for bot/worker endpoints.
- Evidence is not public. In the deployed Render configuration, encrypted evidence bytes are stored in the managed PostgreSQL `evidence_blobs` table alongside separate metadata rows. Uploads are bounded by `EVIDENCE_DATABASE_MAX_BYTES`; the API encrypts bytes with `EVIDENCE_ENCRYPTION_KEY` before committing them. The repository also contains an S3-compatible storage helper for other deployment modes, but it is not the active evidence path in the current Render configuration.
- The service has no public accusation wall, public comments, crowd voting or public evidence gallery.

## Security controls

- Evidence uploads are scanned by ClamAV before persistence. Uploads fail closed if the scanner is unavailable.
- Evidence payloads are Fernet-encrypted in the API before they are stored in PostgreSQL. The same `EVIDENCE_ENCRYPTION_KEY` must be configured on every API instance and backed up separately. Loss of the key makes encrypted evidence and off-site database dumps unrecoverable.
- Evidence metadata and encrypted payloads are separate database rows (`evidence_metadata` and `evidence_blobs`). The API checks the configured database evidence quota before accepting an upload.
- The current Render service uses `EVIDENCE_STORAGE_BACKEND=database`; do not assume that an S3 bucket or S3-scoped API identity is active for evidence in this environment. The optional S3-compatible helper and local Compose configuration are separate deployment paths and must be validated independently before use.
- API and internal responses disable HTTP caching. Audit events record moderation and operational actions.
- Backups are stored locally and can optionally be replicated to an external HTTPS S3-compatible bucket with SHA-256 metadata verification and server-side encryption.

## Current retention behavior

Defaults are configurable. Retention is an engineering control, not a final legal retention schedule.

| Data | Current behavior |
|---|---|
| Community account observations | Purged after 365 days without a new observation (`OBSERVATION_RETENTION_DAYS`) |
| Rate-limit events | Purged after 30 days (`RATE_LIMIT_RETENTION_DAYS`) |
| Evidence attached to rejected or revoked incidents | Purged after 365 days (`EVIDENCE_RETENTION_DAYS`), unless active alert delivery is pending |
| Evidence attached to pending, under-review, disputed or approved incidents | Retained; no automatic purge rule currently applies |
| Incident decisions and review history | Retained |
| Alert delivery history | Retained to support corrections, revocations and auditability |
| Audit events | Retained; no automatic purge rule currently applies |
| Privacy requests | Retained; no automatic purge rule currently applies |
| PostgreSQL database, including encrypted evidence blobs | Stored by the managed database provider; confirm provider-side encryption, retention, access controls and point-in-time recovery settings |
| Off-site encrypted database dumps | Delivered to configured superadmin Telegram chats; retention and independent recovery copies must be managed by the operator |

## User rights workflow and known limitation

- A user can request an export of data associated with their Telegram account. The current export includes incident records involving the account, account aliases, observations, community ownership and admin memberships, a network role assignment (if any), incident assignments created by or assigned to the account, review actions initiated by that account, metadata for evidence files uploaded by the account (never the file bytes), with large evidence, assignment, review and audit histories capped at 500 entries per category, action names/timestamps from the account's own audit events, and privacy requests, including the Telegram ID of the reviewer and review note for the account's own requests. Evidence file bytes, other reviewers' private notes, delivery history and audit-event details that may reference other accounts are excluded.
- A user can submit a deletion request, withdraw it while it is still pending, and authorized network moderators can approve or reject it.
- Withdrawal changes only the request status; it does not delete account data.
- An approved deletion request does not erase every incident involving the requester. If the account appears in several complaints, only the specific incident whose appeal was upheld (API dispute outcome `overturned`, resulting in `revoked`) is eligible for removal/redaction. Other complaints remain intact, including those whose appeals were rejected and whose incident decisions remain in force.
- When a network moderator resolves a disputed incident as `overturned`, the API now performs the scoped removal operation: it deletes that incident's evidence objects and metadata, replaces its target Telegram ID with `0`, clears its public summary, and redacts its report description and free-text appeal reasons. The incident remains as a revoked, non-identifying record so its decision and audit references remain intact.
- Only the appealed incident is changed. Other incidents involving the same Telegram account, their evidence, and other submitters' records remain untouched.
- Correction deliveries are queued only for communities that received the original approved alert. Each pending correction temporarily retains the original Telegram ID in its own delivery snapshot; the API clears that snapshot after Telegram confirms successful delivery. Failed evidence cleanup returns a retryable error before the database transaction commits.
- **The separate generic privacy-request workflow is still decision-only.** Approving that request does not execute account-wide erasure or invoke the successful-appeal operation. Do not describe a generic deletion request as completed merely because it was approved.
- Other reviewers' private notes are excluded from a user's export. Community ownership and admin membership are included only for communities where the account has that relationship; no other community member roster is exported.
- Corrections and revocations are delivered to communities that received the original alert; they are not suppressed by a community's network disconnect.

## Related policy and operations drafts

- `docs/PRIVACY_NOTICE_DRAFT.md` — user-facing privacy notice draft; not publishable until completed and legally reviewed.
- `docs/TERMS_DRAFT.md` — terms draft; not a contract until completed and legally reviewed.
- `docs/MODERATION_POLICY.md` — internal moderation and correction standards.
- `docs/INCIDENT_RESPONSE.md` — security incident response procedure.
- `docs/PRODUCTION_READINESS.md` — remaining operator and production gates.

## Decisions required before production

1. Legal review of lawful basis, roles/controller relationships, notice/consent language, data-subject rights, cross-border transfers and applicable retention obligations.
2. Verify the scoped appealed-incident removal rule in staging: remove only the incident whose appeal was upheld (`overturned`/`revoked`), its evidence and identifying/report content; retain unrelated complaints and minimal audit/delivery correction history.
3. Define a retention schedule for incident records, evidence, appeals, delivery history, audit events and privacy requests.
4. Publish a user-facing privacy notice and terms before collecting real incident reports.
5. Complete a security assessment and penetration test.
6. Test encryption-key backup and recovery, off-site backup restoration, ClamAV signature refresh and failure recovery in staging.
