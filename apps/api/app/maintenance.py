"""Daily privacy retention scheduler for the API deployment."""
import asyncio
import logging
import os
import urllib.error
import urllib.request

logging.basicConfig(level=logging.INFO)
log = logging.getLogger("blacklist-retention")

API_URL = os.getenv("API_URL", "http://api:8000").rstrip("/")
SECRET = os.getenv("BOT_INTERNAL_SECRET", "")
INTERVAL = max(3600, int(os.getenv("RETENTION_RUN_INTERVAL_SECONDS", "86400")))

def run_purge():
    if not SECRET:
        raise RuntimeError("BOT_INTERNAL_SECRET is required by the retention worker")
    request = urllib.request.Request(
        API_URL + "/internal/retention/purge",
        data=b"{}",
        headers={"X-Internal-Secret": SECRET, "Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(request, timeout=60) as response:
        if response.status != 200:
            raise RuntimeError(f"Retention endpoint returned HTTP {response.status}")
        return response.read().decode("utf-8")

async def main():
    log.info("Retention scheduler started; interval=%s seconds", INTERVAL)
    while True:
        try:
            result = await asyncio.to_thread(run_purge)
            log.info("Retention run completed: %s", result)
        except Exception:
            log.exception("Retention run failed; will retry at next interval")
        await asyncio.sleep(INTERVAL)

if __name__ == "__main__":
    asyncio.run(main())
