# BLACKLIST NETWORK — Moderation and correction policy

This policy is an operational baseline for moderators. It does not replace applicable law or the final user-facing terms and privacy notice.

## 1. Core standard

An incident submission is an allegation, not a finding of guilt. A Telegram ID identifies an account only. Moderators must not infer a real-world identity, motive or culpability from an ID, username, profile photo or a single ambiguous observation.

The network exists to exchange narrowly scoped community-safety alerts, not to shame, punish, expose or create a permanent public blacklist.

## 2. Submission quality

A submission should contain:
- the relevant Telegram account ID;
- a specific incident category;
- a concise factual description with dates/context where known;
- evidence that the submitter is authorized to share and that is relevant to the claim;
- a clear distinction between direct observation, third-party statement and inference.

Reject or request clarification where the submission is vague, unsupported, retaliatory, duplicative, outside scope, or includes excessive unrelated personal information. Do not request more sensitive information merely because it might be available.

## 3. Independent review

- A submitter must not review, approve, reject, resolve or revoke their own incident.
- Reviewers must disclose conflicts and recuse themselves where impartiality may reasonably be questioned.
- Review decisions must record a reason and the reviewer identity in the restricted audit trail.
- Approval requires a reasoned assessment that the evidence supports the narrow alert summary. Uncertainty must be stated rather than hidden.
- No crowd voting or popularity score may influence a decision.

## 4. Alert minimization

An alert must contain only information necessary for a receiving community to understand the approved concern and take proportionate protective action. Do not include private evidence, unrelated personal details, speculation, insults or claims of verified real-world identity.

Only active approved incidents may trigger new alerts. Delivery is limited to communities where the account was observed through bot-accessible updates. A missing match is not a safety guarantee.

## 5. Appeals, corrections and revocations

- Make the appeal route accessible and explain what information is useful to challenge a decision.
- Review appeals independently from the original submitter and, where practicable, the original decision-maker.
- If a material factual error is established, correct the record promptly and preserve an auditable history of the correction.
- If the basis for an alert no longer stands, revoke it and queue a correction notice for every community that received the original alert.
- Correction/revocation notices must not be suppressed by a community disconnect. If delivery fails because the bot is absent, retain the retryable notice and resume delivery when the bot is re-added.
- Do not silently rewrite a delivered alert without a correction notice.

## 6. Evidence handling

Evidence is private and accessible only to authorized central reviewers and operators with a documented need. Community administrators cannot view evidence submitted by other communities. Do not download, copy, forward or discuss evidence outside the case workflow. Record access where supported. Report suspected exposure immediately under the incident-response procedure.

## 7. Privacy and retention

Collect the minimum necessary information. Use the configured retention schedule only as an interim engineering default until a legally reviewed schedule is approved. Do not promise deletion merely because a request was approved; the current workflow records the decision but does not execute erasure. Escalate deletion, legal-hold and backup questions to the designated privacy owner.

## 8. Moderator conduct and escalation

Moderators must be factual, neutral and respectful. Threats, coercion, retaliation, conflicts of interest, evidence tampering, unauthorized access and attempts to identify an account holder beyond available evidence require escalation to a senior moderator or security owner. Remove access promptly when a moderator no longer needs it.

## 9. Decision checklist

Before approval, confirm:
1. The report is within the Service's scope.
2. The account ID is correctly recorded.
3. Evidence is relevant, sufficiently specific and lawfully shareable to the best of the submitter's knowledge.
4. The alert wording does not overstate what the evidence proves.
5. The reviewer is independent and has no unmanaged conflict.
6. The summary is minimal and does not disclose private evidence.
7. The decision and reason are recorded.

When in doubt, do not activate an alert. Request clarification, reject the submission or escalate for independent review.

## 10. Scoped removal after a successful appeal

- An appeal is successful only when the dispute outcome is recorded as `overturned` and the corresponding incident is revoked. A decision of `upheld` means the original incident remains in force.
- If the same Telegram account appears in several complaints, a successful appeal applies only to the specific incident that was appealed. Do not bulk-delete, merge or suppress the account's other incidents.
- The appealed incident must be excluded from active account lookup and future alerting. Its identifying/report content and attached evidence are the removal scope; unrelated incident content and evidence remain untouched.
- Preserve the appeal outcome, moderator decision, audit trail and delivery/correction history needed to demonstrate review and correction. Do not erase records belonging to other submitters.
- Approval of a privacy request is not proof that the removal operation completed. Record execution separately, make it idempotent, and retain a retryable state if private evidence storage cannot be cleaned up.
