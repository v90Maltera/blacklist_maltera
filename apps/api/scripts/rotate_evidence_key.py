"""Re-encrypt stored evidence with the primary Fernet key.

Configure EVIDENCE_ENCRYPTION_KEY=new and EVIDENCE_ENCRYPTION_KEYS=old1,old2
on every API instance before running this command. Re-run safely if interrupted.
"""
import asyncio
import logging

from sqlalchemy import select

from app.db import SessionLocal
from app.models import EvidenceMetadata
from app.storage import rotate_evidence_key

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger("blacklist-evidence-key-rotation")


async def main() -> None:
    scanned = 0
    rotated = 0
    async with SessionLocal() as db:
        result = await db.stream_scalars(
            select(EvidenceMetadata.storage_key).order_by(EvidenceMetadata.created_at.asc())
        )
        async for key in result:
            scanned += 1
            if await asyncio.to_thread(rotate_evidence_key, key):
                rotated += 1
            if scanned % 100 == 0:
                log.info("Processed %s evidence objects; rotated=%s", scanned, rotated)
    print(f"Evidence key rotation complete: scanned={scanned}, rotated={rotated}")


if __name__ == "__main__":
    asyncio.run(main())
