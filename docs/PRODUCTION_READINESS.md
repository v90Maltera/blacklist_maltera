# Production readiness checklist

This checklist distinguishes repository work from activities that require an operator, infrastructure access or independent review. A checked item means the artifact exists in the repository; it does not mean the external environment has been provisioned or validated.

## Repository artifacts prepared

- [x] Staging deployment and validation runbook: `docs/STAGING_RUNBOOK.md`.
- [x] Repeatable staging smoke command: `ops/staging-smoke.sh`.
- [x] Least-privilege off-site backup policy and lifecycle templates.
- [x] Draft privacy notice: `docs/PRIVACY_NOTICE_DRAFT.md`.
- [x] Draft terms of service: `docs/TERMS_DRAFT.md`.
- [x] Moderator decision/correction standard: `docs/MODERATION_POLICY.md`.
- [x] Security incident response runbook: `docs/INCIDENT_RESPONSE.md`.
- [x] Example Caddy TLS reverse proxy configuration: `ops/Caddyfile.example`.
- [x] Successful-appeal incident-scoped evidence deletion and content redaction with preserved audit/correction history; see `docs/MODERATION_POLICY.md`.
- [x] User-facing account data export, deletion-request submission/withdrawal and request-status UI, plus a separate network-moderator review queue; see `docs/DATA_HANDLING.md`.

## Operator actions still required

- [ ] Choose the legal operator/controller and fill every required placeholder in the privacy notice and terms.
- [ ] Obtain independent legal review for operating jurisdictions, lawful bases, rights handling, cross-border transfers, age restrictions, terms, liability and retention.
- [ ] Approve a data-retention and deletion/anonymization policy, including approved incidents, evidence, correction obligations, audit trails, legal holds and backups.
- [ ] Define, legally review and implement any broader generic privacy-request deletion/anonymization workflow; the user export and review queue are now available, but approval still records a decision only and does not erase account-wide data.
- [ ] Verify the successful-appeal redaction and evidence-cleanup path in staging, including retry after storage failure and delivery-snapshot clearing after Telegram acknowledgement.
- [ ] Provision a dedicated staging host and DNS records; install Docker Compose and Caddy; use `ops/Caddyfile.example` after replacing domains and matching `WEBHOOK_PATH`.
- [ ] Configure TLS, firewall, host/disk encryption, monitoring, backups and secret management.
- [ ] Create a private external S3-compatible bucket, dedicated credential and lifecycle policy; validate provider semantics.
- [ ] Deploy with synthetic Telegram accounts and complete the Telegram end-to-end, correction-delivery, backup-restore and encryption-key-recovery drills.
- [ ] Verify ClamAV signature update freshness, restart/recovery and resource usage under realistic load.
- [ ] Complete independent security assessment and penetration testing.
- [ ] Establish on-call contacts, access reviews, incident-response exercise and user support/privacy request channels.

## Staging launch sequence

1. Complete legal and privacy decisions before collecting real reports. Use synthetic test accounts only.
2. Provision DNS and host firewall. Keep database, object storage and scanner private.
3. Copy `.env.example` to the host and generate independent secrets. Never commit or send secrets through chat.
4. Configure the external backup bucket and lifecycle retention; preserve a separate offline copy of the evidence encryption key.
5. Replace the hostnames in `ops/Caddyfile.example`, install it as the Caddy configuration, and validate that the webhook path exactly matches `WEBHOOK_PATH`.
6. Start the stack using the staging runbook and run `sh ops/staging-smoke.sh`.
7. Complete Telegram workflow checks, off-site restore and key-recovery drills. Record results and unresolved issues.
8. Do not enable real reporting until all legal, privacy, security and operational gates are signed off.

## Explicit non-goals

- No public accusation feed or public evidence gallery.
- No inference of real-world identity from Telegram IDs.
- No full Telegram membership scan or historical backfill.
- No automatic guilt determination.
- No deletion of remote backups by the replication worker.
