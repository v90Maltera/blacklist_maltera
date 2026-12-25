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

## Next engineering milestones
- [x] Moderator workspace: incident queue, private evidence review, approval/rejection and dispute resolution
- [x] Community-admin incident submission, evidence upload and submitter history
- [x] Submitter appeal flow and community correction notifications
- [x] Add persistent rate limits for submissions, ID lookups, appeals and evidence uploads; cap evidence at five files per incident
- [x] Add live moderator role assignment/revocation, community settings and disconnect controls
- [x] Add account data export, deletion-request review workflow and evidence retention purge endpoint (cron-triggered)
- [x] Add an idempotent Alembic migration for the privacy request workflow on existing installations
- [x] Document stored data categories, access boundaries, retention behavior and unresolved privacy decisions
- [x] Add scheduled evidence, stale-observation and rate-limit-event retention with privacy controls in the dashboard
- [x] Add timestamp indexes for bounded retention cleanup scans
- [x] Add Telegram webhook mode with secret-token validation and database readiness checks
- [x] Preserve correction delivery across community disconnects and requeue corrections when the bot is re-added
- [x] Restrict evidence uploads by incident state and clean up objects after failed metadata writes
- [x] Move evidence to private S3-compatible object storage (RustFS default; external S3-compatible endpoints supported)
- [x] Encrypt evidence payloads with an application-managed Fernet key before local or S3 persistence
- [x] Add a resumable evidence encryption key-rotation procedure with legacy plaintext migration
- [x] Add a checksum-verified, non-destructive migration path for legacy MinIO/S3 evidence objects
- [x] Scope the API's RustFS identity to the evidence bucket instead of using root credentials
- [x] Add fail-closed ClamAV malware scanning before evidence persistence
- [x] Add internal operational metrics, database readiness and scheduled PostgreSQL backups with rotation
- [x] Add optional HTTPS S3-compatible off-site backup replication with SHA-256 verification and server-side encryption
- [x] Add SHA-256-verified off-site dump download for disaster recovery
- [x] Add Telegram operations notifications for permanently failed alert deliveries
- [x] Add disposable PostgreSQL backup/restore regression drill to CI
- [x] Add an isolated staging deployment and validation runbook
- [x] Add a repeatable staging smoke-check script for readiness, encrypted evidence storage and ClamAV
- [x] Add least-privilege off-site backup IAM and lifecycle policy templates with regression tests
- [ ] Configure and validate a real external backup bucket with lifecycle retention
- [ ] Perform a production-like staging restore drill
- [x] Add a live EICAR/clean-payload ClamAV smoke-test script
- [x] Add scheduled/manual integration workflow for clean-file acceptance and EICAR malware rejection against ClamAV
- [ ] Validate ClamAV signature freshness and scanner recovery in staging
- [ ] Complete legal/privacy review before accepting live reports
