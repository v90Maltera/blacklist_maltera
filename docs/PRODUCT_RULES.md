# Product and moderation rules

## Purpose
BLACKLIST NETWORK is a private, centrally moderated incident-intelligence service for participating Telegram communities. It is not a public accusation board and does not determine real-world identity or guilt.

## Record lifecycle
- `pending`: submitted; no group alert may be sent.
- `under_review`: moderator requested more review; no alert.
- `approved`: central moderator decision; may generate alerts only for communities with a recorded observation.
- `rejected`: not approved; no alert.
- `disputed`: challenge received; corrections are queued for communities that received an earlier alert.
- `revoked`: record withdrawn; corrections are queued for prior recipients.

## Evidence and moderation
- Reports require a reason and acknowledgement.
- Approval requires at least one evidence item.
- A submitter cannot approve their own report.
- Only a neutral, moderator-written summary is sent to groups.
- Evidence is private and available only to network moderators.
- Decisions and access must be auditable.

## Telegram limitations
A bot cannot fetch a complete historical list of members from an arbitrary group. Observation coverage begins when the bot is installed and is limited to Telegram updates delivered to it. A missing observation or lookup match is not proof of safety.

## Abuse controls
- Enforce per-account sliding-window limits: three incident submissions per day, twenty ID lookups per minute, and two appeals per day.
- Log throttled actions without exposing private report material; review abuse patterns before raising limits.

## User rights and safeguards
Provide an appeal route, senior review for disputed records, correction notices, record revocation, access controls, rate limits, abuse reporting, data retention/deletion, and a documented privacy policy before production launch.
