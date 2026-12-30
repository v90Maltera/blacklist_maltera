# MALTERA BLACKLIST

Telegram community incident-intelligence network. The repository contains the MALTERA BLACKLIST application, Telegram bot, moderation workflows and deployment tooling. Public production launch remains blocked on the external legal, privacy and security gates listed below. See `SECURITY.md` for responsible vulnerability reporting and `docs/DATA_HANDLING.md` for the internal data map.

## Stack
- API: FastAPI, SQLAlchemy 2 async, PostgreSQL, Alembic
- Bot: aiogram 3 + aiohttp
- Web: Next.js App Router, TypeScript, Crypt of Maltera — graphite, silver, plum and burgundy design system
- Infrastructure: Docker Compose, PostgreSQL, private S3-compatible evidence storage (RustFS by default)

## Current flows
- Telegram WebApp initData signature verification with bounded parsing, duplicate-field rejection and strict account-ID validation.
- Community registration and account observations from updates available to the bot.
- Community owners manage local admin access, category-specific alert preferences, observation settings, delivery history and safe retries; community admins may only toggle alerts and view confirmed-account counts.
- Community owners have a dedicated `/owner` cabinet for their own groups, local administrator roster, observation settings, alert categories and delivery retries; ordinary community admins do not receive owner or network-staff permissions.
- New community connection requests can be approved or rejected only by a super administrator. Network administrators may manage approved network settings but cannot approve new communities or grant network roles.
- Regular network moderators see unassigned cases and cases assigned to themselves; case details, assignment history and evidence for another moderator's active assignment are restricted. Network admins and senior moderators retain oversight access.
- Network administrators can manage community participation, observation and alert switches, categories, onboarding and audit visibility without super-admin role-grant privileges.
- Moderators can claim and assign cases, review assignment history, filter their own workload and resolve conflicts; active assignments close when a case leaves the review queue.
- Incident submissions from registered community admins.
- Private evidence storage and centrally controlled moderation.
- Approval queues alerts only for communities where an account was observed.
- Appeal/revocation flow queues correction notices to communities that received prior alerts. A successful appeal redacts only that incident's target ID and report text, deletes its evidence objects, preserves the moderation/audit/delivery history, and retains the target ID only in each pending correction delivery until Telegram confirms that correction.
- Audit events and idempotent alert-delivery records; a sent Telegram message is never falsely acknowledged as a send failure when the API acknowledgement times out.
- Account holders can export their account-linked data, submit a deletion request, and withdraw it while it is pending; approval is a review decision only and does not erase records.

## Safety and coverage limits
- Telegram ID identifies an account, not a verified real-world person.
- Telegram does not expose a complete historical member list to bots. Observation coverage begins only after installation and is limited to updates Telegram delivers.
- No match is not a guarantee of safety.
- No public accusation wall, user voting, comments, or automated guilt decisions.
- Only centrally approved active incidents may trigger new alerts.
- Demo activity visualization is illustrative; live counters and lookup are API-backed.
- Internal data-handling map and unresolved privacy decisions: `docs/DATA_HANDLING.md`.

## Local setup
1. Copy `.env.example` to `.env`.
2. Set `BOT_TOKEN`.
3. Replace `POSTGRES_PASSWORD`, `BOT_INTERNAL_SECRET`, `RUSTFS_ROOT_PASSWORD` and `RUSTFS_APP_PASSWORD` with independent long random secrets. Generate a valid `EVIDENCE_ENCRYPTION_KEY` using the Python command in the Operations section.
4. Put your Telegram numeric ID in `SUPERADMIN_IDS`; configure network moderators in `NETWORK_MODERATOR_IDS`.
5. Start API, database and web dashboard:

```bash
docker compose up --build
```

6. Start the Telegram bot profile:

```bash
docker compose --profile telegram up --build
```

Dashboard: http://localhost:3000  
API docs: http://localhost:8000/docs

The dashboard is marked no-index/no-follow and sends defensive response headers. HSTS is configured at the public TLS reverse proxy, not in local development responses.

For a remote staging/production host, set `NEXT_PUBLIC_API_URL` to the browser-reachable HTTPS API origin before building the web container, set `WEB_ORIGIN` to the dashboard origin, and set `WEBAPP_URL` to the HTTPS dashboard URL. The API, dashboard and bot webhook ports bind to `127.0.0.1` on the host by default; put a TLS reverse proxy in front rather than exposing these ports directly. An example Caddy v2 configuration is provided in `ops/Caddyfile.example`; replace the example hostnames and keep its webhook path identical to `WEBHOOK_PATH`.

## Telegram setup
- Add the bot to each group as administrator and enable chat-member updates.
- Disable BotFather privacy mode only if message-based observations are needed.
- Run one bot replica per token unless a shared durable queue and webhook deployment strategy are configured. Polling is the local default; signed-secret webhook mode is implemented.
- The bot cannot backfill historical group members.

## Policy and operations documents

- `docs/PRIVACY_NOTICE_DRAFT.md` — structured privacy-notice draft; required operator, processor, lawful-basis, transfer, age and retention details must be completed and legally reviewed.
- `docs/TERMS_DRAFT.md` — terms draft with jurisdiction-specific placeholders requiring counsel review.
- `docs/MODERATION_POLICY.md` — evidence quality, independent review, minimal alerts, appeals and correction standards.
- `docs/INCIDENT_RESPONSE.md` — security incident containment, key rotation, evidence exposure and recovery runbook.
- `docs/PRODUCTION_READINESS.md` — repository artifacts, external operator actions and staging launch gates.
- `docs/STAGING_RUNBOOK.md` — staging host, secrets, reverse proxy, smoke checks and restore drills.

These policy files are drafts/runbooks, not legal approval or proof that an external environment is configured.

## Production blockers

Do not accept real incident reports until the operator has completed legal/privacy review and published final terms and a privacy notice; approved and implemented a deletion/anonymization policy; provisioned staging with a real external backup bucket; completed production-like database restore and evidence-key recovery drills; validated ClamAV signature freshness and failure recovery; and completed an independent security assessment/penetration test. The repository now includes draft privacy/terms documents, moderation and incident-response procedures, a Caddy reverse-proxy example and a production-readiness checklist, but these do not close the external review or infrastructure gates.

ClamAV scanning is integrated and fails closed when the scanner is unavailable. CI has previously exercised clean-file acceptance and EICAR rejection against a live ClamAV container; production signature freshness and scanner recovery still require staging validation. Local RustFS storage, scheduled retention, dashboard moderation, webhook mode, operational metrics, failure alerts and local database backups are implemented; they are not substitutes for production validation.

**Deletion-request limitation:** approving a deletion request currently records a decision only. It does not erase or anonymize data. Do not tell a requester that deletion is complete until a legally reviewed execution policy has been implemented and the actual operation has been verified.

## Validation

GitHub Actions is configured to validate Python API, migration and off-site backup tests, bot compilation, the Next.js production build, Docker Compose configuration, PostgreSQL backup/restore against a disposable database, and a live RustFS S3 roundtrip using the bucket-scoped API identity. A separate weekly/manual ClamAV integration workflow checks daemon readiness and runs clean-file/EICAR scans. Running these workflows does not provision or validate a real production environment.

## Operations

- `/health` is a liveness check; `/health/ready` verifies database readiness.
- `/internal/metrics` requires `X-Internal-Secret` and returns operational counters.
- Compose starts a daily PostgreSQL backup worker. Optional off-site replication is available with `docker compose --profile offsite-backup up -d backup-offsite`; configure the `OFFSITE_S3_*` values first, create a private bucket and a dedicated credential from `ops/offsite-backup-iam-policy.example.json` (replace the bucket placeholder and align its prefix with `OFFSITE_S3_PREFIX`), and use an HTTPS endpoint. The template grants object-level read/write and multipart-abort access only; it cannot list bucket contents, administer the bucket or delete objects. Apply `ops/offsite-backup-lifecycle.example.json` to a versioned bucket for 90-day current-object retention, 30-day noncurrent-version retention and 7-day incomplete multipart cleanup; verify provider support or adapt the lifecycle rules before applying. Each dump is SHA-256 checked against remote object metadata and uploaded with S3 server-side AES256 encryption by default. Set `OFFSITE_S3_SSE=none` only when the provider guarantees its own at-rest encryption. The worker never deletes remote dumps; configure a lifecycle/retention policy at the storage provider. Dumps are stored in the `backup_data` volume with owner-only file permissions (`0600`) and rotated after `BACKUP_RETENTION_DAYS` (default 14). Encrypt the host volume at the infrastructure layer. This local volume is not an off-site backup; copy dumps to independent storage and perform a production-like staging restore drill before production.
- The retention worker runs daily; configure `EVIDENCE_RETENTION_DAYS` (default 365), `OBSERVATION_RETENTION_DAYS` (default 365), `RATE_LIMIT_RETENTION_DAYS` (default 30) and `RETENTION_RUN_INTERVAL_SECONDS`. Old account observations and rate-limit events are purged; incident decisions, delivery history and audit records are retained. Failed object deletions retain their database metadata and are retried on the next run.
- Verify the live RustFS permissions and encrypted object roundtrip with `docker compose exec -T api python scripts/s3_storage_smoke.py`; this checks put/get/delete using the API's restricted identity.
- RustFS initialization creates a private evidence bucket and a separate bucket-scoped API identity; the API does not use the RustFS root credentials. Set distinct strong `RUSTFS_ROOT_PASSWORD` and `RUSTFS_APP_PASSWORD` values. The app identity has only bucket list/get/put/delete access.
- Evidence uploads are scanned by ClamAV and Fernet-encrypted in the API before being written to local or S3 storage. Generate `EVIDENCE_ENCRYPTION_KEY` with `python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"`, set the same key on every API instance, and store a separate secure backup of it: losing the key makes newly encrypted evidence unrecoverable. Legacy objects written before this feature remain readable and can be encrypted later with the key-rotation script. Set optional comma-separated old keys in `EVIDENCE_ENCRYPTION_KEYS` during rotation. Run `docker compose exec -T api python scripts/clamav_smoke.py` to test clean-file acceptance and EICAR rejection. These are staging checks, not substitutes for monitoring signature freshness. Submitters can add evidence only while an incident is pending or under review; network moderators can also add it during a dispute. Failed database metadata writes trigger best-effort object cleanup. The API rejects detected malware and fails closed with HTTP 503 when scanning is unavailable.

## Telegram webhook mode

Polling is the default for local development. For production, set `BOT_MODE=webhook`, configure `WEBHOOK_BASE_URL` to the public HTTPS URL, set a unique `WEBHOOK_SECRET` (A–Z, a–z, 0–9, `_`, `-`), and configure a TLS-terminating reverse proxy to forward `WEBHOOK_PATH` to the bot service on host loopback port 8081. Do not expose the webhook over plain HTTP on the public internet. Keep the webhook secret private and rotate it if exposed.

## Restore a dump from off-site S3 storage

Download a named dump into the shared backup volume; the helper streams the payload and verifies its SHA-256 metadata before making the file available for restore:

```sh
docker compose --profile offsite-restore run --rm backup-offsite-restore \
  python -u restore_offsite.py --key blacklist-YYYYMMDDTHHMMSSZ.dump
```

First take a fresh snapshot of the current database, then stop all database writers and run the destructive restore helper in a one-shot backup container:

```sh
docker compose exec backup sh -c 'export PGPASSWORD="$POSTGRES_PASSWORD"; pg_dump -h db -U blacklist -d blacklist -Fc -f /backups/pre-offsite-restore.dump'
docker compose stop api bot retention backup
docker compose --profile offsite-backup stop backup-offsite
docker compose run --rm --no-deps -e CONFIRM_RESTORE=YES backup \
  /bin/sh /ops/restore.sh /backups/blacklist-YYYYMMDDTHHMMSSZ.dump
docker compose up -d api bot retention backup
```

Add `--profile offsite-backup` to the final `up` command if off-site replication should resume. Verify `/health/ready`, API logs and representative evidence downloads before reopening traffic.

## Rotate the evidence encryption key

Before rotating, take a fresh PostgreSQL backup and a snapshot/backup of the evidence bucket or local evidence volume.

1. Generate a new Fernet key and back it up securely.
2. Set `EVIDENCE_ENCRYPTION_KEY` to the new primary key and `EVIDENCE_ENCRYPTION_KEYS` to a comma-separated list of the old key(s) in every API instance.
3. Restart all API instances with both new and old keys configured. Stop the retention worker while rotating:
   ```sh
   docker compose up -d --force-recreate api
   docker compose stop retention
   docker compose exec -T api python scripts/rotate_evidence_key.py
   ```
4. The script encrypts legacy plaintext objects and re-encrypts older Fernet objects with the new primary key. It is safe to rerun after interruption; already-current objects are skipped.
5. Verify evidence downloads, remove old keys from `EVIDENCE_ENCRYPTION_KEYS`, then run `docker compose up -d --force-recreate api` and `docker compose up -d retention`.

Keep old keys backed up until the rotation and sample-download checks are complete. Do not remove an old key while any object still depends on it.

## Migrate existing MinIO evidence to RustFS

If an older deployment already has evidence in MinIO, pause writes to the old API, keep the old storage endpoint reachable, and do not delete its container or volume or run `docker compose down -v`. Start the new RustFS-backed stack, then run the non-destructive copy from the API container:

```sh
docker compose exec \
  -e LEGACY_S3_ENDPOINT_URL=http://[old-minio-host]:9000 \
  -e LEGACY_S3_ACCESS_KEY_ID=[old-access-key] \
  -e LEGACY_S3_SECRET_ACCESS_KEY=[old-secret-key] \
  -e LEGACY_S3_BUCKET=blacklist-evidence \
  api python scripts/migrate_s3_objects.py
```

The migration copies every object, verifies SHA-256 after upload, skips identical destination objects, and never deletes the source. Existing legacy objects remain readable but are not retroactively Fernet-encrypted. After migration verification, run the evidence key-rotation procedure to encrypt those legacy objects. Verify evidence downloads and object counts before archiving the old MinIO volume. Keep that volume and a database backup until verification is complete.

## Restore a database backup

Restore is destructive. First stop API and bot writers, verify the selected dump, and take a fresh backup. Then run the restore helper from the backup container with an explicit file path and confirmation:

```sh
docker compose stop api bot retention
docker compose exec -e CONFIRM_RESTORE=YES backup /bin/sh /ops/restore.sh /backups/blacklist-YYYYMMDDTHHMMSSZ.dump
docker compose up -d api bot retention
```

The helper refuses to run without `CONFIRM_RESTORE=YES`. After restore, inspect API logs and verify `/health/ready` before reopening traffic.

Correction and revocation notices are not blocked by a community's network disconnect. If the bot is removed, undeliverable correction events are retried when the bot is added back; ordinary new approval alerts remain suppressed while disconnected.
