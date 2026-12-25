# Roadmap

## Foundation
- [x] Telegram WebApp initData verification
- [x] Harden initData parsing against oversized payloads, duplicate fields and malformed account identifiers
- [x] Enforce independent review for incident decisions and privacy requests
- [x] Community and account observation schema
- [x] Central incident review states
- [x] Private evidence metadata and storage flow
- [x] Alert delivery queue and correction events
- [x] Violet Pulse dashboard shell
- [x] Docker Compose and CI baseline

## Engineering milestones
- [x] Moderator workspace: incident queue, private evidence review, approval/rejection and dispute resolution
- [x] Community-admin incident submission, evidence upload and submitter history
- [x] Submitter appeal flow and community correction notifications
- [x] Persistent rate limits for submissions, ID lookups, appeals and evidence uploads
- [x] Live moderator role assignment/revocation, community settings and disconnect controls
- [x] Account data export, deletion-request review/withdrawal workflow and evidence retention purge endpoint
- [x] Idempotent Alembic migrations for privacy requests and retention indexes
- [x] Data-handling map, access boundaries and current retention behavior
- [x] Telegram webhook mode with secret-token validation and database readiness checks
- [x] Correction delivery across community disconnects and retry on bot re-add
- [x] Evidence upload state restrictions and cleanup after failed metadata writes
- [x] Private S3-compatible evidence storage (RustFS default; external S3-compatible endpoints supported)
- [x] Fernet evidence encryption and resumable key rotation with legacy plaintext migration
- [x] Checksum-verified, non-destructive legacy MinIO/S3 migration
- [x] Bucket-scoped RustFS API identity
- [x] Fail-closed ClamAV malware scanning
- [x] Operational metrics, database readiness and scheduled PostgreSQL backups
- [x] Optional HTTPS S3-compatible off-site backup replication with SHA-256 verification
- [x] SHA-256-verified off-site dump download for disaster recovery
- [x] Telegram operations notifications for permanently failed alert deliveries
- [x] Disposable PostgreSQL backup/restore regression drill in CI
- [x] Staging deployment and validation runbook
- [x] Repeatable staging smoke-check script for readiness, encrypted evidence storage and ClamAV
- [x] Least-privilege off-site backup IAM and lifecycle policy templates
- [x] Draft privacy notice and terms of service for legal completion/review
- [x] Moderator policy for evidence quality, independent decisions, appeals and corrections
- [x] Security incident response runbook
- [x] Caddy TLS reverse-proxy example and production readiness checklist

## External / production gates
- [ ] Complete and approve legal/privacy review; publish final privacy notice and terms
- [ ] Approve and implement deletion/anonymization execution policy (approval currently records a decision only)
- [ ] Configure and validate a real external backup bucket with lifecycle retention
- [ ] Provision staging host, DNS, TLS, firewall, secrets and monitoring
- [ ] Perform a production-like staging restore and evidence-key recovery drill
- [ ] Validate ClamAV signature freshness and scanner recovery in staging
- [ ] Complete independent security assessment and penetration testing
- [ ] Establish operational contacts, access reviews and incident-response exercise
