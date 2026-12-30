# Crypt of Maltera — interface voice and visual style

This is the single copy and visual-language reference for the MALTERA BLACKLIST web app, Telegram bot, notifications, operational messages and future screens.

## Core identity

**Public name:** Склеп Мальтеры  
**Product name:** MALTERA BLACKLIST  
**World:** a gothic underworld archive guarded by keepers. The atmosphere is solemn, mysterious and restrained — never comic, childish or excessively theatrical.

Visual palette:
- Obsidian / near-black backgrounds.
- Aged stone, charcoal and muted graphite surfaces.
- Bone, ash and silver for readable text and details.
- Deep burgundy, plum and muted violet for active elements.
- Candlelight-like warm highlights used sparingly.
- No neon green, lime, bright cyberpunk gradients or cheerful SaaS styling.

Typography:
- Cinzel / classical serif for titles, seals and section headings.
- Cormorant Garamond for optional decorative editorial accents.
- Neutral sans-serif for body copy, forms, tables, IDs and operational details.
- Never sacrifice legibility for atmosphere.

Motifs may include crypt arches, iron gates, seals, candles, mist, stonework, ravens, skeletons and restrained ghost silhouettes. Avoid gore, horror jump-scares, clutter, flashing effects and low-contrast text.

## Vocabulary

| Product concept | Preferred wording |
| --- | --- |
| Main dashboard | Главный зал |
| Public search | Поиск теней / Поиск в архиве |
| Reports / incidents | Записи / дела / летописи |
| Evidence | Свидетельства |
| Moderators | Хранители / модераторы Склепа |
| Community owner | Хранитель сообщества / владелец сообщества |
| Community | Сообщество / зал сообщества |
| Confirmed report | Подтверждено хранителями |
| Pending review | Ожидает проверки хранителей |
| Appeal / dispute | Обращение об оспаривании / повторная проверка |
| Revoked incident | Снято с активного архива / отозвано хранителями |
| Audit log | Книга хранителей / журнал аудита |
| Privacy export | Летопись данных |
| Access control | Печать доступа |
| System/network owner | Верховный хранитель / супер-администратор |

Use role names in the permission and account settings screens where precision matters. Do not replace all formal role names with lore vocabulary.

## Voice rules

1. Speak as a calm archivist or keeper: concise, respectful, composed and direct.
2. Use the gothic metaphor in headings, navigation, empty states, notifications and short status messages.
3. Keep instructions, warnings, forms, evidence requirements, dates, amounts, IDs and permission boundaries literal and unambiguous.
4. Never let a metaphor obscure what happened, what data is affected, what the user must do next, or whether an action succeeded.
5. Never describe an unreviewed allegation as truth, guilt, a confirmed scammer or a proven person. The archive records Telegram accounts and reviewed incidents, not real-world identity.
6. Do not use language that mocks, threatens, shames or dehumanizes a reported account holder or appellant.
7. Keep the same voice in the web app, Telegram bot, email-like notifications, error messages, empty states and admin tools.

## Error message pattern

Preferred structure:
- A brief in-world phrase.
- The actual failure in plain language.
- A concrete next step.

Examples:
- «Архив временно недоступен. Попробуйте ещё раз чуть позже.»
- «Свидетельство не удалось поместить в архив. Проверьте формат и размер файла.»
- «Печать доступа не позволяет открыть это дело. Обратитесь к хранителю сообщества.»
- «Послание отправлено, но список пока не обновился. Обновите страницу.»

Do not expose secrets, environment variable names, stack traces, database details or internal infrastructure identifiers in user-facing errors.

## Trust and safety language

- Public search includes only incidents confirmed by authorized network moderation.
- A pending, rejected, disputed or revoked record must never be presented as a confirmed public result.
- A Telegram ID identifies an account, not necessarily a real-world person.
- Absence of a match is not a guarantee of safety.
- An appeal is a right to request review, not proof of innocence or guilt.
- Successful appeal decisions affect only the incident under appeal; unrelated incidents and required audit history remain intact.
- Be explicit when a privacy request is only approved for a later procedure and has not yet been executed.

## UI quality checklist

- [ ] Every new page and cabinet uses the Crypt palette and typography.
- [ ] Every success, warning, empty state and error uses the same voice.
- [ ] Mobile layout preserves readable labels, controls and contrast.
- [ ] Forms use plain instructions for evidence, IDs, file limits and consequences.
- [ ] Status labels distinguish pending, approved, rejected, disputed, revoked and awaiting execution.
- [ ] The design remains restrained and legible; lore does not obscure security or moderation information.
