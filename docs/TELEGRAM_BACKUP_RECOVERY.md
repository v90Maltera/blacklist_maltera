# Recovery of Telegram-delivered encrypted database backups

This procedure prepares and validates a dump without modifying any database.

## Requirements

- A trusted recovery machine with Python 3 and PostgreSQL client tools (pg_restore).
- The encrypted .dump.enc file delivered by the MALTERA BLACKLIST API.
- The exact EVIDENCE_ENCRYPTION_KEY value copied from the separately secured offline recovery record. Do not store the key beside the backup or in GitHub.

## Decrypt and validate

Install the Python dependency used by the API if it is not already present:

```sh
python -m pip install cryptography
```

Set the key in the recovery shell without putting it in shell history or command arguments, then run:

```sh
python apps/backup/decrypt_telegram_backup.py encrypted-backup.dump.enc recovered.dump
```

The helper refuses to overwrite an existing output, writes the decrypted archive with owner-only permissions, checks the PostgreSQL custom archive using pg_restore --list, and removes the output if validation fails.

## Restore drill — isolated database only

Do not point a restore drill at production. Create a separate, empty staging database with the same PostgreSQL major version or a compatible newer version, then inspect the archive:

```sh
pg_restore --list recovered.dump
```

Restore into the isolated staging database:

```sh
pg_restore --no-owner --no-acl --exit-on-error --dbname="$STAGING_DATABASE_URL" recovered.dump
```

Then run the application read-only health check and verify representative synthetic records, row counts, schema migrations, and encrypted evidence retrieval using the separately recovered encryption key. Never use --clean or --create against a production connection during a drill.

## Important limitations

- A successful pg_restore --list proves archive readability, not successful restoration or application-level recovery.
- The Telegram-delivered file is an encrypted database dump; evidence bytes stored in PostgreSQL are included in that database dump.
- Keep the encryption key independently recoverable. Losing it makes encrypted evidence and encrypted Telegram backups unreadable.
- Record the restore drill date, PostgreSQL versions, archive checksum, result, and operator in the private operations log. Do not publish secrets or backup contents.
