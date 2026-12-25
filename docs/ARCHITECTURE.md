# Architecture

- `apps/bot`: aiogram observer and delivery worker; supports long polling for development and Telegram webhooks for production.
- `apps/api`: FastAPI service, Telegram WebApp authentication, role checks, SQLAlchemy persistence, moderation and internal bot endpoints.
- `apps/web`: Next.js Mini App / Network Console, Violet Pulse palette.
- PostgreSQL: communities, admins, observations, incidents, evidence metadata, decisions, deliveries and audit events.
- Evidence bytes: private S3-compatible object storage (RustFS in Compose); metadata and SHA-256 digest in PostgreSQL. Local filesystem storage remains available through `EVIDENCE_STORAGE_BACKEND=local`.
- Delivery: database-backed queue with processing lease, retry count and unique (incident, community, event type) key.

The initial release is intentionally a single API + bot + web deployment. For production, move delivery to a dedicated durable queue, replace local evidence volume with private object storage, and use Telegram webhooks with secret-token verification.

- `retention` service: daily scheduled call to the internal evidence-retention endpoint; configured by `RETENTION_RUN_INTERVAL_SECONDS` and `EVIDENCE_RETENTION_DAYS`.
- Privacy console: authenticated JSON data export and tracked deletion requests; execution remains a separately audited moderation operation.

- Readiness is exposed at `/health/ready` and checks the database connection; `/internal/metrics` provides authenticated operational counters.
- `backup` service runs scheduled PostgreSQL custom-format dumps into the persistent `backup_data` volume and rotates old files by `BACKUP_RETENTION_DAYS`. Backups must be copied off-host and restore-tested before production use.

- Webhook mode is enabled with `BOT_MODE=webhook`, a public HTTPS `WEBHOOK_BASE_URL`, a Telegram-safe `WEBHOOK_SECRET`, and a TLS-terminating reverse proxy forwarding `WEBHOOK_PATH` to bot port 8081. Polling remains the default for local development.

- Bot operations alerts: after the delivery queue exhausts retries, the bot sends a failure notice to comma-separated `OPS_ALERT_CHAT_IDS`. Configure these Telegram accounts to have started the bot and be authorized to receive operational alerts.

- Evidence payloads are Fernet-encrypted by the API before persistence. The encryption key must be backed up separately and shared across API replicas. RustFS in Compose uses a private bucket and a bucket-scoped IAM user; root credentials are used only for initialization. Set `RUSTFS_ROOT_PASSWORD`, `RUSTFS_APP_PASSWORD`, and `EVIDENCE_ENCRYPTION_KEY` before startup. For external S3-compatible storage, configure `S3_ENDPOINT_URL`, `S3_BUCKET`, `S3_ACCESS_KEY_ID`, `S3_SECRET_ACCESS_KEY`, and `S3_REGION`; enable `S3_SERVER_SIDE_ENCRYPTION` only when supported by the provider.
