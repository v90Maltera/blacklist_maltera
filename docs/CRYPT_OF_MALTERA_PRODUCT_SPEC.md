# Crypt of Maltera — BLACKLIST NETWORK product direction

## Visual identity
The service is part of the Crypt of Maltera project network. Its visual system is Obsidian Gothic:
- Obsidian background: #09080D
- Crypt surface: #17121D
- Dark plum: #2B1728
- Blood accent: #8D263F
- Ash rose: #B58A9D
- Silver text: #B9B4C2

Use blood red sparingly for critical states and destructive actions. Use amber for pending review and muted green for successful verification. Avoid gore, sensationalism, excessive skull motifs, and bright neon gradients.

## Core product rules
- Telegram numeric user ID is the stable account key. Username is a mutable alias.
- A report may be submitted using either an ID or a username.
- Username-based submission is accepted only when the network has previously observed a reliable username-to-ID mapping. Otherwise ask for the numeric ID or wait for a bot observation; never invent an ID.
- Username lookup resolves the latest observed mapping and then searches incidents by numeric Telegram ID. The UI/API must disclose that the mapping is based on the bot's last observation, because Telegram does not offer bots a general endpoint to resolve arbitrary user usernames.
- Reports remain pending until network moderation approves them. Only approved incidents trigger community alerts.
- A successful appeal revokes only the specific incident under appeal. Other incidents for the same Telegram ID remain intact.
- The owner/super-admin is the only role that can grant or revoke network administrative roles. Community admins only manage their own connected community settings.
- Evidence access is restricted; public search returns only approved/disputed incident summaries and evidence metadata must not expose private files.
- Every moderation decision and privileged change is audit logged.

## Roles
- Super admin: full network control, role grants, global settings and audit access.
- Senior moderator: escalations, incident and appeal review.
- Network moderator: incident and appeal review.
- Community admin: manage only the Telegram community they administer.
- User: search, submit reports and appeal incidents involving their own account.

## Community alerts
Notify only communities where the bot is installed, active, opted into network alerts, and where the account is observed or joins later. Never broadcast a report to unrelated chats. A Telegram bot cannot reliably enumerate every existing member; join notifications and observed messages are the practical signal.

## Moderation and appeals
- Preserve a separate incident record for every complaint.
- Require an explanation and supporting evidence for an appeal.
- Appeal reviewers must not decide their own submitted incidents.
- An overturned appeal revokes only that incident and queues correction notices for communities that received the original alert.
- Preserve decision and delivery audit history after revocation.

## Roadmap
1. Stable identity and incident intake.
2. Evidence upload and malware scanning.
3. Central moderation and appeals.
4. Owner-managed categories and role permissions.
5. Community onboarding, alerts and correction notices.
6. Audit, analytics, retention and backups.
7. Public API and third-party bot integrations.
