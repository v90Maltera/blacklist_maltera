# Security incident response runbook

This runbook covers suspected compromise, evidence exposure, credential leakage, malware-scanner failure and integrity issues. Adapt contact details and legal notification obligations before production.

## 1. Owners and contacts

- Incident commander: [REQUIRED: primary and backup]
- Security/technical lead: [REQUIRED]
- Privacy/legal contact: [REQUIRED]
- Hosting provider escalation: [REQUIRED]
- Telegram bot owner: [REQUIRED]
- External counsel / insurer (if applicable): [REQUIRED]

Keep this contact sheet outside the application repository and update it during access reviews.

## 2. Severity guide

- **Critical:** confirmed unauthorized access to private evidence, encryption keys, production database or privileged credentials; confirmed bulk exfiltration; active attacker control of service.
- **High:** suspected unauthorized access, integrity manipulation of incident decisions, widespread alert misdelivery, malware scanner bypass or loss of backup integrity.
- **Moderate:** isolated account compromise, limited service disruption, failed security control with no evidence of exposure.
- **Low:** blocked probes, isolated suspicious requests or routine operational failures without impact.

Escalate severity when facts are uncertain and sensitive evidence may be involved.

## 3. First response

1. Open a restricted incident record; assign an incident ID, commander and technical lead.
2. Record discovery time, affected systems, reporter, observed indicators and actions taken.
3. Preserve relevant logs and metadata with access controls; do not copy private evidence into public tickets or chat.
4. If compromise is active, isolate affected services or credentials. Prefer disabling a compromised integration over leaving it exposed.
5. Pause new incident approvals/alert distribution if integrity or authorization is uncertain. Keep correction/revocation delivery available where safe.
6. Do not destroy logs, database snapshots or object versions needed to understand the event.

## 4. Credential or key exposure

- Revoke/rotate the exposed token, password or access key using the provider's supported procedure.
- Rotate Telegram bot tokens through BotFather if exposed; update the bot/API configuration and verify the old token no longer works.
- Rotate internal API credentials and S3 application credentials; confirm the old identity is disabled.
- For an exposed evidence-encryption key, follow the documented multi-key rotation procedure. Preserve a secure backup of the old key until every object has been migrated and verified. Do not remove a key prematurely.
- Assume any data accessible to the exposed credential may have been read or changed; determine scope from available logs and provider audit records.

## 5. Evidence or account-data exposure

1. Restrict access to the affected bucket, endpoint, account or dashboard.
2. Preserve access logs, object versions, audit events and relevant timestamps.
3. Identify affected records and communities without spreading the evidence further.
4. Engage the privacy/legal owner immediately to assess applicable notification duties, deadlines and affected-person communications.
5. Do not claim that data was not accessed unless logs and provider evidence support that conclusion.
6. Record remediation, user notifications and the rationale for any decision not to notify.

## 6. Integrity and alert correction

If an unauthorized or materially inaccurate alert may have been delivered:
- pause further new alerts while validating the incident;
- identify every community that received the affected message;
- correct or revoke the incident through the normal independent review workflow;
- ensure correction notices are queued for all original recipients, including disconnected communities;
- verify delivery acknowledgements and retain retry state;
- document the decision and any residual delivery failures.

Never silently delete the record while leaving previously delivered alerts uncorrected.

## 7. Recovery

- Restore only from checksum-verified backups.
- Restore into an isolated environment first where feasible.
- Verify database readiness, representative evidence decryption, role assignments, audit integrity, alert queue state and correction delivery.
- Re-enable new submissions/approvals only after the incident commander and security lead approve.
- Monitor failed deliveries, storage access, scanner readiness, authentication failures and unexpected role changes.

## 8. Closure and lessons learned

Document timeline, root cause, impact, affected data, containment, recovery, notifications, evidence preservation and follow-up owners. Convert corrective actions into tracked issues with deadlines. Review this runbook after each significant incident and at least quarterly.

## 9. Before production

Fill all owner/contact placeholders, agree an on-call escalation path, verify provider audit-log availability, establish legal notification decision-making, and conduct a tabletop exercise. This document alone is not an incident-response capability.
