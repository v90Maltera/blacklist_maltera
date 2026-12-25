# BLACKLIST NETWORK

Telegram community incident-intelligence network. This repository is an early runnable foundation, not a production-ready public service.

## Stack
- API: FastAPI, SQLAlchemy 2 async, PostgreSQL, Alembic
- Bot: aiogram 3 + aiohttp
- Web: Next.js App Router, TypeScript, Violet Pulse design system
- Infrastructure: Docker Compose, PostgreSQL, private evidence volume

## Current working flows
1. Telegram WebApp initData is signature-verified against the bot token; expired or forged payloads are rejected.
2. Network roles are configured by Telegram numeric IDs in environment variables. Community admin membership is synchronized by the bot.
3. Bot registration and group/member/message updates create community and account-observation records. Coverage starts only after the bot is added and only for updates Telegram actually delivers.
4. Registered community admins can submit an incident with Telegram ID, category, detailed explanation and acknowledgement.
5. Evidence is stored outside the public web root with restrictive file permissions and SHA-256 metadata. Only network moderators can retrieve evidence through the authenticated API.
6. A network moderator can approve, reject or return an incident for review. Approval requires evidence and a second actor (submitter cannot approve their own report).
7. Approval queues alerts only for communities where the account was observed. The bot worker delivers alerts with retry/idempotency tracking.
8. Appeals mark an incident disputed and queue corrections to communities that received a delivered alert. Super admins can revoke records and queue revocation corrections.

## Safety and coverage limits
- Telegram ID identifies an account, not a verified real-world person.
- The bot cannot fetch a complete historical member list. Observations are not retroactive and coverage is not guaranteed.
- A missing match is not a safety guarantee.
- No user comments, public accusation wall, voting or automated guilt decision exists.
- Only centrally approved active incidents can create new warning deliveries.
- The demo dashboard's activity chart is explicitly illustrative; counters and account lookup are API-backed.

## Local setup
1. Copy .env.example to .env.
2. Set BOT_TOKEN to the Telegram bot token.
3. Replace POSTGRES_PASSWORD and BOT_INTERNAL_SECRET with independent long random values.
4. Put your Telegram numeric ID in SUPERADMIN_IDS; add network moderators to NETWORK_MODERATOR_IDS.
5. Run: docker compose up --build
6. To run the Telegram bot too: docker compose --profile telegram up --build

Dashboard: http://localhost:3000
API docs: http://localhost:8000/docs

This is not production-complete. Object storage, malware scanning, retention/deletion automation, rate limiting, complete moderator UI, webhook deployment, metrics/alerts, backup automation, penetration testing and independent legal review remain required before real-world launch.
