# Architecture

- `apps/bot`: aiogram long-polling observer and delivery worker.
- `apps/api`: FastAPI service, Telegram WebApp authentication, role checks, SQLAlchemy persistence, moderation and internal bot endpoints.
- `apps/web`: Next.js Mini App / Network Console, Violet Pulse palette.
- PostgreSQL: communities, admins, observations, incidents, evidence metadata, decisions, deliveries and audit events.
- Evidence bytes: private persistent volume; metadata and SHA-256 digest in PostgreSQL.
- Delivery: database-backed queue with processing lease, retry count and unique (incident, community, event type) key.

The initial release is intentionally a single API + bot + web deployment. For production, move delivery to a dedicated durable queue, replace local evidence volume with private object storage, and use Telegram webhooks with secret-token verification.
