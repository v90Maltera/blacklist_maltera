# Staging deployment runbook

This runbook is for an isolated staging environment. Do not use real incident reports, real evidence or production user data during initial validation. A successful staging run does not replace legal review or a penetration test.

## 1. Host and network

- Use a dedicated Linux host with Docker Engine and the Compose v2 plugin.
- Plan at least 4 GB RAM for the complete stack; ClamAV can consume substantial memory during signature updates and scans.
- Configure DNS and TLS for the dashboard, API and Telegram webhook.
- Keep PostgreSQL, RustFS and ClamAV private to the Compose network. The dashboard, API and bot ports are bound to host loopback by default.
- Configure the host firewall so only the TLS reverse proxy is reachable from the public internet.
- Create a private external S3-compatible bucket for off-site database backups. Use a dedicated credential with the object-level permissions in `ops/offsite-backup-iam-policy.example.json`; replace `REPLACE_WITH_PRIVATE_BUCKET` with the exact bucket name and keep the `blacklist-db/` prefix aligned with `OFFSITE_S3_PREFIX`. The template grants only object read/write and multipart-abort permissions for `blacklist-db/*`; it cannot list bucket contents, administer the bucket or delete objects.

Enable bucket versioning, block all public access, enable default at-rest encryption and apply `ops/offsite-backup-lifecycle.example.json` as the lifecycle configuration. It expires current backups after 90 days, noncurrent versions after 30 days and aborts incomplete multipart uploads after 7 days. For AWS S3, the following commands apply the bucket-side controls (after setting the bucket name):

```sh
export OFFSITE_S3_BUCKET="your-private-bucket"
aws s3api put-public-access-block --bucket "$OFFSITE_S3_BUCKET" \
  --public-access-block-configuration BlockPublicAcls=true,IgnorePublicAcls=true,BlockPublicPolicy=true,RestrictPublicBuckets=true
aws s3api put-bucket-versioning --bucket "$OFFSITE_S3_BUCKET" \
  --versioning-configuration Status=Enabled
aws s3api put-bucket-encryption --bucket "$OFFSITE_S3_BUCKET" \
  --server-side-encryption-configuration '{"Rules":[{"ApplyServerSideEncryptionByDefault":{"SSEAlgorithm":"AES256"}}]}'
aws s3api put-bucket-lifecycle-configuration --bucket "$OFFSITE_S3_BUCKET" \
  --lifecycle-configuration file://ops/offsite-backup-lifecycle.example.json
```

Create a dedicated IAM user/role and attach the prefix-scoped permissions from `ops/offsite-backup-iam-policy.example.json` after replacing the bucket placeholder. Do not use account root credentials in the application. If versioning is disabled, remove the noncurrent-version and expired-delete-marker lifecycle rule fields before applying the policy. Confirm that the provider supports the S3 lifecycle and public-access controls used by the template; for a non-AWS provider, configure equivalent restrictions in its console/API.

## 2. Configure secrets and public URLs

Copy `.env.example` to `.env`. Generate independent random secrets; do not reuse the same value for database, internal API, RustFS root, RustFS application or webhook credentials.

Example secret generation:

```sh
openssl rand -hex 32
python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
```

Set at least:

- `APP_ENV=production`
- `POSTGRES_PASSWORD`
- `BOT_TOKEN`
- `BOT_INTERNAL_SECRET`
- `SUPERADMIN_IDS` to the staging operator's numeric Telegram ID
- `RUSTFS_ROOT_PASSWORD` and `RUSTFS_APP_PASSWORD`
- `EVIDENCE_ENCRYPTION_KEY` and a separately secured offline copy
- `WEB_ORIGIN=https://console.example.org`
- `NEXT_PUBLIC_API_URL=https://api.example.org`
- `WEBAPP_URL=https://console.example.org`
- `BOT_MODE=webhook`
- `WEBHOOK_BASE_URL=https://bot.example.org`
- `WEBHOOK_PATH=/telegram/webhook`
- `WEBHOOK_SECRET` generated with `openssl rand -hex 32`
- `OFFSITE_S3_ENDPOINT_URL`, `OFFSITE_S3_ACCESS_KEY_ID`, `OFFSITE_S3_SECRET_ACCESS_KEY`, and `OFFSITE_S3_BUCKET`

The frontend API URL is embedded at build time. Rebuild the web image whenever `NEXT_PUBLIC_API_URL` changes. Keep `BOT_INTERNAL_SECRET` identical in the API, bot and retention worker environments.

## 3. Start the stack

```sh
docker compose up -d --build
docker compose --profile telegram up -d --build bot
docker compose --profile offsite-backup up -d --build backup-offsite
```

### TLS reverse proxy

An example Caddy v2.10+ configuration is provided in `ops/Caddyfile.example`. Install Caddy on the host, replace `console.example.org`, `api.example.org` and `bot.example.org` with the DNS names you control, and ensure all three DNS records point to the host. The Caddy listener must be the only public entry point; keep Compose services bound to loopback and do not expose internal ports. Caddy obtains and renews certificates automatically when DNS and inbound HTTP/HTTPS reachability are correctly configured.

The webhook matcher in the example is `/telegram/webhook`; keep it identical to `WEBHOOK_PATH` in `.env`. If you change the path, change both configurations. Validate the installed Caddy configuration before reloading it.

The example forwards:
- `https://console.example.org` to host loopback port 3000.
- `https://api.example.org` to host loopback port 8000, with a request-body cap slightly above the default 12 MB evidence limit.
- `https://bot.example.org/telegram/webhook` to host loopback port 8081.

Do not expose RustFS console/API ports, PostgreSQL or ClamAV publicly.

## 4. Validate readiness and evidence handling

```sh
sh ops/staging-smoke.sh
docker compose logs --tail=200 api bot clamav rustfs
```

The smoke script checks database readiness, encrypted S3 evidence roundtrip, ClamAV clean-file acceptance/EICAR rejection and current Compose service status. It does not verify Telegram delivery, external backup restore or encryption-key recovery; perform those drills separately.

Confirm ClamAV has completed signature initialization and that signature updates continue to work. The clean/EICAR smoke test confirms basic scanner connectivity and detection; it does not prove signature freshness or resilience under load.

In a dedicated staging Telegram group:
1. Add the bot as administrator and enable chat-member updates.
2. Confirm community registration and admin synchronization.
3. Observe a test account join/message and confirm an observation is recorded.
4. Submit a clearly labelled synthetic incident with test-only evidence.
5. Verify independent moderator review, approval, delivery, appeal, dispute resolution and revocation.
6. Confirm that disconnected communities do not receive new approval alerts but still receive corrections for alerts they previously received.
7. Confirm that a submitter cannot review, resolve or revoke their own incident, and cannot review their own privacy request.

Use synthetic test accounts only. Never use a real person as a test accusation.

## 5. Validate backups and recovery

- Confirm local dumps are created with mode `0600`.
- Confirm off-site objects appear in the private bucket and carry SHA-256 metadata.
- Configure a lifecycle policy at the storage provider; the replication worker intentionally does not delete remote backups.
- In an isolated restore environment, download a named off-site dump with `restore_offsite.py`, verify its checksum, restore it into a disposable database, apply migrations and run smoke checks.
- Back up the Fernet key separately from both database and object storage. Perform a documented key-recovery drill before rotating it.
- Do not test destructive restore commands against the live staging database without a separate snapshot and explicit approval.

## 6. Monitoring and exit criteria

Review `/health/ready`, protected `/internal/metrics`, API/bot/ClamAV logs, failed deliveries, backup replication logs and storage capacity. Confirm alert retries and operations notifications behave as expected.

Staging is not production approval. Before accepting real reports, complete:
- Independent legal/privacy review and published terms/privacy notice.
- A defined and implemented deletion/anonymization policy, including backups and audit obligations.
- Production-like off-site restore and encryption-key recovery drills.
- ClamAV signature freshness and failure-recovery validation.
- Security assessment and penetration testing.
- Incident-response, moderator access-review and backup-retention procedures.

## 7. Rollback

For an application rollback, stop the bot and API writers first, deploy the previously validated image/commit, then verify database migration compatibility and readiness. Do not run `docker compose down -v`; it deletes persistent volumes. For database recovery, follow the destructive restore procedure in the README and restore only from a checksum-verified backup.
