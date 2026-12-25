# Privacy notice — working draft

BLACKLIST NETWORK processes Telegram account identifiers, group identifiers, observations, incident descriptions, evidence metadata, moderation decisions and delivery records to operate a participating-community warning service.

The service must clearly identify its operator, lawful basis, contact channel, retention schedule, hosting regions, processors and user-rights process before launch. Evidence must remain private, be access-logged and be deleted according to a published schedule. Community administrators must be told what bot observations are collected and how to disconnect a community.

This document is a product draft, not legal advice or a publishable privacy policy. Obtain qualified legal review for each launch jurisdiction.


## Implemented privacy controls (engineering baseline)

- Authenticated account export is available at `GET /api/v1/privacy/export`. It includes account-linked incidents, observations and review history, but never exposes private evidence file contents.
- Account deletion requests can be submitted and tracked through `/api/v1/privacy/requests`. Network moderators review requests; approval records a decision but does not silently erase incident history or trigger an unreviewed destructive operation.
- Evidence retention cleanup is exposed as an internal-secret-protected cron endpoint: `POST /internal/retention/purge`. Configure `EVIDENCE_RETENTION_DAYS` (default 365; enforced range 30–3650 days) and schedule the endpoint externally.
- The current purge only removes evidence attached to rejected or revoked incidents, older than the retention period, and with no queued/processing deliveries. Incident decisions, delivery history and audit records remain.
- This is an engineering baseline, not a complete legal policy. Publish jurisdiction-specific retention periods and a verified deletion execution procedure before launch.
