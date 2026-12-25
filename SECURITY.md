# Security Policy

## Project status

BLACKLIST NETWORK is an early runnable foundation and is not approved for production incident reporting until the blockers in the README and roadmap are closed. Do not upload real incident evidence or production secrets to public issues or test environments.

## Reporting a vulnerability

- Prefer GitHub's private vulnerability reporting for this repository if it is enabled.
- If private reporting is unavailable, contact the repository maintainer privately through GitHub before publishing details.
- Do not include real Telegram IDs, group identifiers, incident descriptions, evidence files, access tokens, encryption keys or database dumps in a public issue.
- Include the affected commit, component, reproduction steps, impact and any suggested mitigation. Redact personal data and secrets.

## Scope

Security reports are especially important for:
- Telegram WebApp \`initData\` verification and role checks.
- Community isolation and access to evidence.
- Internal bot/worker endpoints and secret handling.
- Incident approval, appeal, correction and revocation workflows.
- File upload scanning, evidence encryption and object storage permissions.
- Delivery idempotency, backups, restore and retention.

## Supported code

Only the current \`main\` branch is actively developed. No response-time or remediation SLA is promised. Do not assume a vulnerability is fixed until a corrective commit and validation are available.
