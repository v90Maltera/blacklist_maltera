# BLACKLIST NETWORK — Product Roadmap

This roadmap defines the product surfaces for four distinct audiences. It is a planning document, not a claim that every item is already implemented or production-enabled. Features must respect the moderation, privacy, evidence-retention and security rules in the repository.

## Product invariants

- Public lookup returns only active, centrally approved incidents.
- Pending, under-review, rejected, disputed and revoked incidents never appear in public lookup or public counters.
- Telegram numeric user ID is the stable account key; usernames are aliases and may change.
- A successful appeal affects only the specific incident. Other incidents for the same account remain intact.
- Reporter identity and private evidence are never exposed publicly or to communities.
- New alerts contain only the minimum approved summary and go only to communities where the account was observed by the bot.
- No crowd voting, public comments, public accusation wall, automated guilt scoring or public reporter identities.
- Every privileged action is authorized server-side and recorded in the audit trail.

## 1. Public users

### Account safety lookup
- Search by Telegram numeric ID or current @username.
- Show only active approved incidents, with category, concise approved summary, date and incident reference.
- Show a clear neutral “no confirmed record found” result; never reveal pending or rejected reports.
- Explain that a Telegram ID identifies an account, not a verified real-world person, and that no match is not a safety guarantee.
- Rate-limit lookups and protect username resolution from enumeration.

### Submit a report
- Submit by numeric ID or username, resolving usernames to the stable numeric ID.
- Guided category selection and structured factual description.
- Up to six image/PDF attachments OR one video attachment; enforce type and size limits on both client and server.
- Preview before submission, upload progress, retryable upload failures and clear validation errors.
- Allow evidence to be added later while the incident is pending/under review.
- Return a reference number and show status/history in the personal cabinet.
- Prevent accidental duplicate submissions without blocking genuinely separate incidents.

### Personal cabinet and rights
- List own reports, statuses, moderator requests and decisions.
- Add clarifications/evidence where permitted.
- Submit an appeal against a specific approved incident with supporting evidence.
- Track appeal status and outcome.
- Export account-linked data and submit/withdraw privacy requests.
- Explain retention and correction policies in plain language.
- Never expose internal reviewer notes, other reporters or private community data.

## 2. Community owners

### Community onboarding and ownership
- Connect a Telegram group/channel after bot installation and required permissions are verified.
- Verify ownership/admin rights using Telegram data, not self-declared usernames.
- Show bot permissions and observation coverage limitations.
- Support safe ownership transfer and recovery procedures.

### Community control panel
- View only communities the owner is authorized to manage.
- Manage local community admins and moderators with least-privilege permissions.
- Enable/disable network participation, alerts and observations independently.
- Configure alert categories and delivery preferences.
- Preview the minimal alert template before enabling notifications.
- Review alert delivery status and retryable failures without viewing private evidence.
- View aggregate community analytics: observations, lookups, delivered alerts and coverage start date.
- Disconnect a community with confirmation, audit record and clear explanation of effects.
- Maintain an immutable history of ownership and settings changes.

## 3. Network moderators

### Case review workspace
- Unified queue for pending and under-review incidents.
- Filters by category, age, status, duplicate target account and assignment.
- Case detail with report, evidence viewer, file metadata and malware-scan status.
- Distinguish direct evidence, third-party claims and inference.
- Request clarification or additional evidence.
- Approve with a concise public alert summary, reject with a reason, or return for revision.
- Assign/reassign cases and escalate complex cases.
- Prevent submitters from reviewing their own incidents and support conflict recusal.
- Ensure each decision records reviewer, timestamp, reason and previous/new status.

### Appeals and corrections
- Separate appeal queue for disputed approved incidents.
- Independent reviewer assignment where practicable.
- Compare original decision and appeal evidence.
- Uphold or reject appeal with a reason.
- If upheld, revoke/redact only the appealed incident, preserve audit history, remove its evidence according to policy and queue correction notices to communities that received the original alert.
- Track correction delivery and retry failures.
- Never erase unrelated incidents for the same Telegram account.

### Moderator quality and safety
- Personal workload and turnaround metrics, visible only to authorized staff.
- Quality review of overturned decisions and sampled cases.
- Moderator complaints and escalation to senior moderators.
- No public popularity scores or incentives based solely on approval volume.
- Restrict access to sensitive evidence and log evidence access.

## 4. Network administration

### Roles and access
- Super-admin/owner controls the network.
- Admin permissions are explicitly granted and scoped.
- Senior moderators supervise queues, appeals and moderator quality.
- Moderators receive only case-review permissions.
- Community owners and local admins cannot grant network-wide roles.
- All authorization is enforced by the API, never only by hiding frontend controls.
- Support role expiry, revocation and emergency lockout.

### Network operations
- Global overview: active communities, approved accounts, pending cases, appeals and alert-delivery health.
- Manage category definitions and moderation policy versions.
- Manage network moderators, senior moderators and administrators.
- Review community onboarding, ownership disputes and abuse reports.
- Configure notification templates and operational thresholds.
- Monitor API, bot, database, object storage, malware scanner and backup health.
- Manage retention jobs, backup verification and recovery drills.
- Incident response controls: pause new approvals/alerts, preserve audit records and communicate service status.
- Export audit records for authorized compliance review.

### Audit, privacy and security
- Append-only audit history for privileged actions and moderation decisions.
- Record actor, action, object, timestamp, reason and relevant before/after state.
- Minimize personal data and apply documented retention periods.
- Private encrypted evidence storage, malware scanning and restricted download authorization.
- No evidence payloads in application logs or public URLs.
- Rate limits, abuse detection, session validation and secret rotation procedures.
- Data export/deletion requests must not be marked completed until the approved operation is actually executed and verified.

## Suggested delivery order

1. **Reliability and submission UX:** fix report validation, upload progress/errors, six-image/PDF-or-one-video rules, retry behavior and server-side enforcement.
2. **User cabinet:** report history, evidence additions, appeal status and privacy-request status.
3. **Community owner workspace:** ownership verification, role management, settings and delivery history.
4. **Moderator workspace:** queue filters, assignments, evidence viewer, requests for clarification and decision history.
5. **Administration workspace:** scoped role management, audit search, policy/category controls and network health.
6. **Operational hardening:** durable evidence storage, malware scanner monitoring, backups/restore drills, retention execution, legal/privacy review and end-to-end verification.

## Release discipline

- Implement and commit work on `feature/staging-deploy`.
- Keep production deployment separate from repository changes.
- When Vercel deployment limits are exhausted, continue code and documentation work without repeatedly attempting deployments.
- Before enabling real public submissions, close the external production-readiness gates in `docs/PRODUCTION_READINESS.md`.
- Do not describe a feature as live until its deployment and behavior have been verified.


## Implemented while preparing the next release

- [x] Added aggregate-only community owner analytics: observed account count, active community-admin count, delivered/queued/failed alert totals. The API returns metrics only for communities where the requesting Telegram account is an active community admin; it does not expose member IDs or evidence.
- [x] Added owner dashboard metric cards for those aggregates.
- [x] Enforced evidence attachment policy server-side: up to six image/PDF files OR one video, never a mixture. This is enforced even when evidence is added later from the report history.
- [ ] Deploy and verify these changes after the Vercel deployment quota resets; API deployment must also be checked before considering the owner analytics live.


## Additional implementation completed

- [x] Community owners can add and remove local community administrators by Telegram numeric ID. Changes are audited, only an active community administrator or network super-admin can manage the list, and the last active administrator cannot be removed.
- [x] Community dashboard returns the active local administrator IDs only to an authenticated administrator of that same community.
- [x] Added a private “records about my account” endpoint and screen. An authenticated Telegram account can see the status of records about itself without seeing reporter identities, private evidence, or internal moderator notes.
- [x] Added a personal privacy center: account data export, deletion-request submission, request status, and withdrawal of pending requests.
- [x] Added a moderator privacy-request queue with independent review and an explicit warning that approval is not execution of deletion.
- [x] Added moderator workload overview: global pending/under-review/appeal counts and each moderator's own decision totals.
- [ ] Add durable case assignment/reassignment with conflict checks and a database migration before presenting assignment as available.
- [ ] Add local community moderator roles distinct from community administrators, with verified Telegram rights and a migration.
- [ ] Add configurable per-community alert categories and delivery windows.
- [ ] Add coverage start date, alert delivery retry controls and ownership transfer workflow.
- [ ] Add automated retention execution verification, off-site backup/restore drills and scanner/storage health alerts.

These changes are committed to `feature/staging-deploy`. They are repository changes only and are not considered live until the API and frontend are deployed and verified.


- [x] Added a community-scoped notification delivery history that hides target account IDs and private evidence.
- [x] Added a guarded retry action for failed community notifications. It requires an active community admin, enabled network/alerts, a failed delivery, and an incident status compatible with the notification type; retries are rate-limited and audited.
- [ ] Add community-level delivery filters and pagination for large networks.


- [x] Added a distinct `network_admin` role. Network admins can moderate cases, review privacy requests, manage incident categories, approve/reject community onboarding and read the audit log; they cannot grant/revoke network-wide roles or use super-admin-only controls.
- [x] Network-wide role grants remain super-admin-only, and network-admin authorization is enforced in the API rather than only in the interface.


- [x] Added network-admin access to list active communities and independently enable/disable network participation, observations and alerts. Every change is serialized, audited with before/after values and enforced server-side.


- [x] Added per-community alert category preferences for community administrators. Empty selection means all active categories; selected categories are validated against the active network category catalog and applied before new approval notifications are queued.
- [x] Added a database migration for category preferences; the API container applies Alembic migrations on startup.
- [x] Added moderator assignment history, self-assignment, senior/admin reassignment, unassignment, assignment filters and workload counts. Assignments are released when a case is appealed or a moderation decision closes the active review.


- [x] Assignment enforcement is server-side: ordinary moderators cannot take over another moderator's assigned case, and only the assigned moderator or senior/network administrators can complete it.
- [x] The reporter and the reported Telegram account are both barred from reviewing or resolving their own case.
- [x] Category preferences are checked again at delivery time, so a queued alert is cancelled if a community disables that category before it is sent.


- [x] Hardened the frozen initial migration: it now builds and drops the exact pre-incremental schema without private SQLAlchemy column-collection mutation, and excludes tables/columns introduced by later revisions.
- [x] Allowed network administrators to submit staff appeals through the same controlled appeal workflow as other network moderators.

- [x] Applied network-admin moderator permissions consistently to community incident submissions and evidence uploads, matching the central authorization helper.

- [x] Added a secret-safe internal Telegram identity check: API reports only its bot numeric ID, and the bot compares it with its own Telegram identity at startup. A mismatch stops the bot with a non-secret diagnostic; a not-yet-deployed API endpoint is tolerated during rolling updates.
